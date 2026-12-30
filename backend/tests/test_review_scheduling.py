"""Scenarios 1 to 11 and 25 of docs/spec.md section 8: review scheduling and caps (spec 4.6).

Written by the agent at Diogo's request (S4 thread); `tests/acceptance/` stays his. The queue
rules the spec leaves open are in DECISIONS.md D-022, and who gets a slot of the day in D-078.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import fsrs
import pytest
from activity.models import SessionEvent
from activity.services import record_review, start_activity
from content.models import DailyReviewQueue, Flashcard, ReviewLog
from content.parser import parse_markdown
from content.services import approve_card, import_content, rate_card, review_queue, reviews_today
from django.contrib.auth import get_user_model
from django.utils import timezone
from organization.models import Area, Concept, Settings, Subtopic

pytestmark = pytest.mark.django_db

BAHIA = ZoneInfo("America/Bahia")
NOW = datetime(2026, 11, 3, 10, 0, tzinfo=BAHIA)


@pytest.fixture
def subtopic():
    area = Area.objects.create(name="Programação")
    concept = Concept.objects.create(area=area, name="Orientação a objetos")
    return Subtopic.objects.create(concept=concept, name="Encapsulamento")


def make_cards(subtopic, count, approve=True):
    lines = "\n".join(f"- C{n}: Frente {n} :: Verso {n}" for n in range(1, count + 1))
    import_content(subtopic, parse_markdown(f"## Ideia central\nX.\n\n## Flashcards\n{lines}\n"))
    cards = list(Flashcard.objects.filter(subtopic=subtopic).order_by("id"))
    if approve:
        for card in cards:
            approve_card(card)
    return cards


def graduate(card, at):
    """Two Good ratings 10 minutes apart take a new card out of learning into review."""
    rate_card(card, "good", now=at, enable_fuzzing=False)
    rate_card(card, "good", now=at + timedelta(minutes=10), enable_fuzzing=False)
    card.refresh_from_db()


def set_caps(owner, review=None, new=None):
    settings = Settings.load(owner)
    if review is not None:
        settings.review_cap = review
    if new is not None:
        settings.new_card_cap = new
    settings.save()


def retrievability(card):
    return fsrs.Scheduler().get_card_retrievability(fsrs.Card.from_dict(card.fsrs_card), NOW)


def test_1_rating_updates_the_card_through_py_fsrs_and_saves_a_review_log(subtopic):
    for rating in ("again", "hard", "good"):
        (card,) = make_cards(Subtopic.objects.create(concept=subtopic.concept, name=rating), 1)
        before = dict(card.fsrs_card)

        log = rate_card(card, rating, now=NOW, enable_fuzzing=False)

        card.refresh_from_db()
        assert card.fsrs_card != before
        assert card.due == fsrs.Card.from_dict(card.fsrs_card).due
        assert log.rating == rating
        assert log.fsrs_log["card_id"] == card.pk


def test_2_there_is_no_easy_rating(subtopic):
    (card,) = make_cards(subtopic, 1)

    with pytest.raises(ValueError):
        rate_card(card, "easy", now=NOW)

    assert "easy" not in ReviewLog.Rating.values
    assert not ReviewLog.objects.exists()


def test_3_with_30_cards_due_and_a_cap_of_20_the_queue_has_20(owner, subtopic):
    for days, card in enumerate(make_cards(subtopic, 30)):
        graduate(card, NOW - timedelta(days=10 + days))

    assert len(review_queue(owner, now=NOW)) == 20


def test_4_the_cards_picked_have_the_lowest_retrievability(owner, subtopic):
    for days, card in enumerate(make_cards(subtopic, 30)):
        graduate(card, NOW - timedelta(days=10 + days))

    picked = {card.id for card in review_queue(owner, now=NOW)}

    values = {card.id: retrievability(card) for card in Flashcard.objects.all()}
    left_out = [value for card_id, value in values.items() if card_id not in picked]
    assert max(values[card_id] for card_id in picked) <= min(left_out)


def test_5_cards_left_out_stay_due_with_their_due_date_unchanged(owner, subtopic):
    for days, card in enumerate(make_cards(subtopic, 30)):
        graduate(card, NOW - timedelta(days=10 + days))
    dues = {card.id: card.due for card in Flashcard.objects.all()}

    picked = {card.id for card in review_queue(owner, now=NOW)}

    left_out = Flashcard.objects.exclude(id__in=picked)
    assert left_out.count() == 10
    assert all(card.due == dues[card.id] for card in left_out)
    next_day = review_queue(owner, now=NOW + timedelta(days=1))
    assert {card.id for card in next_day} <= set(dues)
    assert len(next_day) == 20


def test_6_with_8_new_cards_and_a_cap_of_5_the_queue_introduces_5(owner, subtopic):
    cards = make_cards(subtopic, 8)

    queue = review_queue(owner, now=NOW)

    assert [card.id for card in queue] == [card.id for card in cards[:5]]


def test_7_pending_suspended_and_rejected_cards_never_enter_the_queue(owner, subtopic):
    cards = make_cards(subtopic, 3, approve=False)
    Flashcard.objects.filter(id=cards[1].id).update(state=Flashcard.State.SUSPENDED)
    Flashcard.objects.filter(id=cards[2].id).update(state=Flashcard.State.REJECTED)

    assert review_queue(owner, now=NOW) == []
    assert reviews_today(owner, now=NOW) == 0


def test_8_reviews_today_never_exceeds_the_remaining_cap(owner, subtopic):
    cards = make_cards(subtopic, 5)
    for card in cards[:3]:
        rate_card(card, "again", now=NOW, enable_fuzzing=False)
    set_caps(owner, review=4)

    later = NOW + timedelta(minutes=5)

    # One slot left; the three same-day repeats are in the queue but not in the count.
    assert reviews_today(owner, now=later) == 1
    assert len(review_queue(owner, now=later)) == 4


def test_8_the_api_shows_only_the_capped_count_never_overdue_totals(subtopic, client):
    # The API reads the real clock, so these cards are due relative to it, not to NOW.
    for days, card in enumerate(make_cards(subtopic, 30)):
        graduate(card, timezone.now() - timedelta(days=60 + days))

    today = client.get("/api/reviews/today/").json()
    home = client.post("/api/home/", content_type="application/json").json()
    nav = client.get("/api/nav-summary/").json()

    assert today["count"] == home["reviews_today"] == nav["reviews_today"] == 20
    # Only N and the cards: no overdue total, and no due date to count days overdue from.
    assert set(today) == {"count", "cards"}
    assert not {"due", "fsrs_card"} & set(today["cards"][0])
    assert set(home) == {
        "return_session",
        "last_stop",
        "resume",
        "next_steps",
        "flagged_subtopics",
        "reviews_today",
        "warmup",
        "has_subtopics",
        "studied_today",
        "plan_week",
    }
    assert set(nav) == {"reviews_today", "pending_cards", "studied_pending_cards"}


def test_9_changing_the_review_cap_changes_todays_remaining_count(owner, subtopic):
    cards = make_cards(subtopic, 5)
    for card in cards[:3]:
        rate_card(card, "good", now=NOW, enable_fuzzing=False)

    set_caps(owner, review=4)
    assert reviews_today(owner, now=NOW) == 1

    set_caps(owner, review=20)
    assert reviews_today(owner, now=NOW) == 2


def test_10_a_review_at_22_30_in_bahia_counts_toward_that_bahia_day(owner, subtopic):
    cards = make_cards(subtopic, 2)
    late = datetime(2026, 11, 3, 22, 30, tzinfo=BAHIA)  # 01:30 UTC on Nov 4
    rate_card(cards[0], "good", now=late, enable_fuzzing=False)
    set_caps(owner, review=1)

    assert reviews_today(owner, now=late + timedelta(minutes=20)) == 0
    assert reviews_today(owner, now=datetime(2026, 11, 4, 8, 0, tzinfo=BAHIA)) == 1


def test_11_a_card_failed_and_shown_again_the_same_day_uses_no_other_slot(owner, subtopic):
    cards = make_cards(subtopic, 3)
    rate_card(cards[0], "again", now=NOW, enable_fuzzing=False)
    later = NOW + timedelta(minutes=5)

    queue = review_queue(owner, now=later)
    assert queue[0].id == cards[0].id
    assert reviews_today(owner, now=later) == 2

    rate_card(cards[0], "again", now=later, enable_fuzzing=False)
    assert reviews_today(owner, now=later) == 2


def test_11_the_api_count_leaves_out_the_card_shown_again_the_same_day(subtopic, client):
    cards = make_cards(subtopic, 3)
    rate_card(cards[0], "again", enable_fuzzing=False)
    # The API reads the real clock: the minutes until the card is due again are skipped.
    Flashcard.objects.filter(pk=cards[0].pk).update(due=timezone.now())

    today = client.get("/api/reviews/today/").json()

    # Revisões tells a card shown again from one of the day's N by these two numbers differing.
    assert [card["id"] for card in today["cards"]] == [card.id for card in cards]
    assert today["count"] == client.get("/api/nav-summary/").json()["reviews_today"] == 2


def test_25_completing_a_concept_keeps_its_cards_in_review(owner, subtopic):
    make_cards(subtopic, 1)
    # Concept status is derived from its subtopics (spec 4.4.6): all completed means completed.
    subtopic.study_status = Subtopic.StudyStatus.COMPLETED
    subtopic.save()

    assert len(review_queue(owner, now=NOW)) == 1


def test_40_an_approved_card_is_subject_to_the_new_card_cap(owner, subtopic):
    # The part of scenario 40 that waited for the queue (see test_card_approval.py).
    make_cards(subtopic, 2)
    set_caps(owner, new=1)

    assert len(review_queue(owner, now=NOW)) == 1


# New cards wait for room (DECISIONS.md D-078). The return session's picks are in test_home.py.


def make_pile(subtopic, *, due, new):
    """`due` cards already due and then `new` ones never reviewed, all approved."""
    cards = make_cards(subtopic, due + new)
    for days, card in enumerate(cards[:due]):
        graduate(card, NOW - timedelta(days=10 + days))
    return cards[:due], cards[due:]


def ids(cards):
    return {card.id for card in cards}


def test_new_cards_take_only_the_slots_the_due_cards_leave(owner, subtopic):
    due, new = make_pile(subtopic, due=18, new=8)

    queue = review_queue(owner, now=NOW)

    # The screen's order did not change: new cards come before the due ones.
    assert [card.id for card in queue[:2]] == [card.id for card in new[:2]]
    assert ids(queue[2:]) == ids(due)
    assert DailyReviewQueue.objects.get().offered == 20


def test_no_new_card_enters_while_the_due_cards_fill_the_cap(owner, subtopic):
    due, _ = make_pile(subtopic, due=30, new=8)
    dues = {card.id: card.due for card in due}

    queue = review_queue(owner, now=NOW)

    assert len(queue) == 20
    assert ids(queue) <= ids(due)
    left_out = Flashcard.objects.filter(id__in=ids(due) - ids(queue))
    assert {card.id: card.due for card in left_out} == {
        card_id: dues[card_id] for card_id in ids(due) - ids(queue)
    }
    assert DailyReviewQueue.objects.get().offered == 20


def test_a_new_card_enters_again_once_the_pile_is_below_the_cap(owner, subtopic):
    _, new = make_pile(subtopic, due=4, new=3)

    set_caps(owner, review=4)
    assert not ids(review_queue(owner, now=NOW)) & ids(new)

    set_caps(owner, review=5)
    assert ids(review_queue(owner, now=NOW)) & ids(new) == {new[0].id}


def test_new_cards_introduced_today_still_count_against_their_cap(owner, subtopic):
    _, new = make_pile(subtopic, due=3, new=8)
    for card in new[:2]:
        rate_card(card, "good", now=NOW, enable_fuzzing=False)

    queue = review_queue(owner, now=NOW + timedelta(minutes=1))

    assert ids(queue) & ids(new) == ids(new[2:5])
    assert reviews_today(owner, now=NOW + timedelta(minutes=1)) == 6


@pytest.mark.parametrize(("due", "expected"), [(6, 8), (9, 8)])
def test_reviews_today_drops_by_one_per_card_rated_with_new_cards_waiting(
    owner, subtopic, due, expected
):
    make_pile(subtopic, due=due, new=8)
    set_caps(owner, review=8)
    counts = [reviews_today(owner, now=NOW)]

    # Due cards first, so a freed slot could wrongly let one more new card in.
    for card in reversed(review_queue(owner, now=NOW)):
        rate_card(card, "good", now=NOW, enable_fuzzing=False)
        counts.append(reviews_today(owner, now=NOW))

    assert counts == list(range(expected, -1, -1))
    assert DailyReviewQueue.objects.get().offered == expected


def test_someone_elses_due_cards_do_not_hold_my_new_ones(owner, subtopic):
    make_pile(subtopic, due=30, new=0)
    bruno = get_user_model().objects.create_user("bruno")
    area = Area.objects.create(owner=bruno, name="Inglês")
    theirs = Subtopic.objects.create(
        concept=Concept.objects.create(area=area, name="Verbos"), name="Presente"
    )
    mine = make_cards(theirs, 2)

    assert ids(review_queue(bruno, now=NOW)) == ids(mine)
    assert not ids(review_queue(owner, now=NOW)) & ids(mine)


# How long each review took (DECISIONS.md D-070).


def review_event(owner, started_at):
    event = start_activity(SessionEvent.Kind.REVIEW_SESSION, owner=owner)
    SessionEvent.objects.filter(pk=event.pk).update(started_at=started_at)
    event.refresh_from_db()
    return event


def test_a_review_stores_the_span_of_its_event_in_milliseconds(owner, subtopic, monkeypatch):
    (card,) = make_cards(subtopic, 1)
    event = review_event(owner, NOW - timedelta(seconds=12, microseconds=345_678))
    monkeypatch.setattr(timezone, "now", lambda: NOW)

    log = record_review(event, flashcard=card, rating="good")

    log.refresh_from_db()
    event.refresh_from_db()
    assert event.completed_at == NOW
    assert log.fsrs_log["review_duration"] == 12_345


def test_a_clock_that_steps_back_never_stores_a_negative_duration(owner, subtopic, monkeypatch):
    (card,) = make_cards(subtopic, 1)
    event = review_event(owner, NOW + timedelta(seconds=1))
    monkeypatch.setattr(timezone, "now", lambda: NOW)

    log = record_review(event, flashcard=card, rating="good")

    assert log.fsrs_log["review_duration"] == 0


def test_the_duration_does_not_change_the_schedule(subtopic):
    plain, timed = make_cards(subtopic, 2)
    graduate(plain, NOW)
    graduate(timed, NOW)
    later = NOW + timedelta(days=3)

    without = rate_card(plain, "good", now=later, enable_fuzzing=False)
    rate_card(timed, "good", now=later, review_duration=90_000, enable_fuzzing=False)

    plain.refresh_from_db()
    timed.refresh_from_db()
    assert without.fsrs_log["review_duration"] is None
    assert timed.due == plain.due
    assert {**timed.fsrs_card, "card_id": None} == {**plain.fsrs_card, "card_id": None}


def test_the_reviews_endpoint_stores_the_duration(client, owner, subtopic):
    (card,) = make_cards(subtopic, 1)
    event = review_event(owner, timezone.now() - timedelta(seconds=30))

    response = client.post(
        "/api/reviews/",
        {"event": event.pk, "flashcard": card.pk, "rating": "good"},
        content_type="application/json",
    )

    assert response.status_code == 201
    event.refresh_from_db()
    duration = ReviewLog.objects.get().fsrs_log["review_duration"]
    assert duration >= 30_000
    assert duration == (event.completed_at - event.started_at) // timedelta(milliseconds=1)

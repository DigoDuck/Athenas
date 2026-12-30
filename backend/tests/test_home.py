"""Scenarios 12 to 14 and 51 of the home slice (S6): the home screen and the return session.

Written by the agent at Diogo's request (S6 thread); `tests/acceptance/` stays his. 51 is the new
scenario docs/plan.md names for S6. The rules the spec leaves open are in DECISIONS.md D-026.
The warm-up and `GET /api/session/` (D-066) are at the end, also written by the agent, and so are
the cards a return session takes (D-078).
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from activity.models import SessionEvent
from activity.services import (
    complete_activity,
    in_return_session,
    open_home,
    review_cap_today,
    session_state,
    start_activity,
)
from content.models import DailyReviewQueue, Flashcard
from content.parser import parse_markdown
from content.services import (
    approve_card,
    create_manual_card,
    import_content,
    rate_card,
    review_queue,
)
from django.utils import timezone
from organization.models import Area, Concept, Settings, Step, Subtopic, Track

pytestmark = pytest.mark.django_db

Kind = SessionEvent.Kind
BAHIA = ZoneInfo("America/Bahia")
MONDAY = datetime(2026, 11, 2, 20, 0, tzinfo=BAHIA)
THURSDAY = datetime(2026, 11, 5, 9, 0, tzinfo=BAHIA)
FRIDAY = datetime(2026, 11, 6, 9, 0, tzinfo=BAHIA)
DOC = "## Objetivo\nA.\n\n## Ideia central\nB.\n\n## Flashcards\n{cards}\n"


@pytest.fixture
def subtopic(owner):
    area = Area.objects.create(name="Programação")
    concept = Concept.objects.create(area=area, name="Orientação a objetos")
    subtopic = Subtopic.objects.create(concept=concept, name="Encapsulamento")
    cards = "\n".join(f"- C{n}: Frente {n} :: Verso {n}" for n in range(1, 11))
    import_content(subtopic, parse_markdown(DOC.format(cards=cards)))
    for card in Flashcard.objects.all():
        approve_card(card)
    # Ten new cards with room for all of them, so only a return session can hold N at 5.
    settings = Settings.load(owner)
    settings.new_card_cap = 10
    settings.save()
    return subtopic


def session_at(owner, when, kind=Kind.READING, subtopic=None, completed=True):
    """An activity finished (or abandoned) at a given moment, as the measurement sees it."""
    subjects = {"subtopic": subtopic, "block_order": 0} if kind == Kind.READING else {}
    event = start_activity(kind, owner=owner, **subjects)
    if completed:
        complete_activity(event)
    finished = when if completed else None
    SessionEvent.objects.filter(pk=event.pk).update(
        started_at=when, ended_at=finished, completed_at=finished
    )
    return event


def make_due(count, *, now):
    """The first `count` cards, reviewed long ago and due by `now`, the most forgotten first."""
    cards = list(Flashcard.objects.order_by("id")[:count])
    for index, card in enumerate(cards):
        # Two Good ratings 10 minutes apart take a new card out of learning.
        at = now - timedelta(days=60 - index)
        rate_card(card, "good", now=at, enable_fuzzing=False)
        rate_card(card, "good", now=at + timedelta(minutes=10), enable_fuzzing=False)
    return [card.id for card in cards]


def queue_ids(owner, now):
    """What Revisões gets at `now`, in a return session or not."""
    cap = review_cap_today(owner, now=now)
    return [card.id for card in review_queue(owner, now=now, return_cap=cap)]


def test_12_last_session_on_monday_opening_on_friday_starts_a_return_session(owner, subtopic):
    session_at(owner, MONDAY, subtopic=subtopic)
    make_due(10, now=FRIDAY)
    Track.objects.create(name="Back-end").steps.create(concept=subtopic.concept)

    home = open_home(owner, now=FRIDAY)

    assert home["return_session"] is True
    assert home["reviews_today"] == 5
    assert home["last_stop"]["subtopic"] == subtopic.pk
    # Only the point where Diogo stopped and the reviews; nothing else competes for attention.
    assert home["next_steps"] == []


def test_13_last_session_on_monday_opening_on_thursday_is_not_a_return_session(owner, subtopic):
    session_at(owner, MONDAY, subtopic=subtopic)

    home = open_home(owner, now=THURSDAY)

    assert home["return_session"] is False
    assert home["reviews_today"] == 10


def test_14_reviews_done_in_the_return_session_count_toward_that_days_cap(owner, subtopic):
    session_at(owner, MONDAY, subtopic=subtopic)
    settings = Settings.load(owner)
    settings.review_cap = 8
    settings.save()
    make_due(10, now=FRIDAY)

    cards = list(Flashcard.objects.order_by("id"))
    rate_card(cards[0], "good", now=FRIDAY, enable_fuzzing=False)
    session_at(owner, FRIDAY, kind=Kind.REVIEW_SESSION)
    # One card rated, and its completed review event, do not end the return session.
    assert in_return_session(owner, now=FRIDAY) is True
    assert open_home(owner, now=FRIDAY)["reviews_today"] == 4

    for card in cards[1:5]:
        rate_card(card, "good", now=FRIDAY, enable_fuzzing=False)
    later = FRIDAY + timedelta(hours=1)

    # After 5 reviews the normal cap of 8 applies, and the 5 cards already seen leave 3.
    assert in_return_session(owner, now=later) is False
    assert open_home(owner, now=later)["reviews_today"] == 3


def test_14_another_activity_completed_today_ends_the_return_session(owner, subtopic):
    session_at(owner, MONDAY, subtopic=subtopic)
    session_at(owner, FRIDAY, subtopic=subtopic)

    assert in_return_session(owner, now=FRIDAY + timedelta(minutes=5)) is False


def test_15_an_abandoned_activity_does_not_end_the_absence(owner, subtopic):
    session_at(owner, MONDAY, subtopic=subtopic)
    session_at(owner, MONDAY + timedelta(days=2), subtopic=subtopic, completed=False)

    assert in_return_session(owner, now=FRIDAY) is True


def test_no_return_session_before_the_first_session(owner, subtopic):
    assert in_return_session(owner, now=FRIDAY) is False


def test_51_each_load_of_the_home_screen_records_app_opened(subtopic, client):
    client.post("/api/home/", content_type="application/json")
    client.post("/api/home/", content_type="application/json")

    opened = SessionEvent.objects.filter(kind=Kind.APP_OPENED)
    assert opened.count() == 2
    # Opening the app is never a session, so it cannot end an absence either (D-020).
    assert not opened.exclude(completed_at=None).exists()


def test_51_opening_the_app_does_not_count_as_a_session(owner, subtopic):
    session_at(owner, MONDAY, subtopic=subtopic)
    session_at(owner, MONDAY + timedelta(days=2), kind=Kind.APP_OPENED, completed=False)

    assert in_return_session(owner, now=FRIDAY) is True


def test_the_review_screen_gets_at_most_5_cards_in_a_return_session(owner, subtopic, client):
    session_at(owner, timezone.now() - timedelta(days=4), subtopic=subtopic)
    due = make_due(10, now=timezone.now())

    today = client.get("/api/reviews/today/").json()

    assert [card["id"] for card in today["cards"]] == due[:4:-1]
    assert client.get("/api/nav-summary/").json()["reviews_today"] == 5
    assert client.get("/api/session/").json()["warmup"]["reviews"] == 5
    assert today["count"] == 5
    assert len(today["cards"]) == 5


def test_a_return_session_takes_the_due_cards_most_likely_to_be_recalled(owner, subtopic):
    session_at(owner, MONDAY, subtopic=subtopic)
    due = make_due(8, now=FRIDAY)
    settings = Settings.load(owner)
    settings.review_cap = 7
    settings.save()

    picked = queue_ids(owner, FRIDAY)
    # The most recently reviewed first, and none of the two new cards.
    assert picked == due[:2:-1]

    for card in Flashcard.objects.filter(id__in=picked):
        rate_card(card, "good", now=FRIDAY, enable_fuzzing=False)

    # Over: the normal rule again, the most forgotten first, with 2 slots left of the cap of 7.
    assert in_return_session(owner, now=FRIDAY) is False
    assert queue_ids(owner, FRIDAY) == due[:2]


def test_new_cards_wait_until_the_return_session_ends(owner, subtopic):
    session_at(owner, MONDAY, subtopic=subtopic)
    due = make_due(2, now=FRIDAY)

    assert queue_ids(owner, FRIDAY) == due[::-1]
    assert open_home(owner, now=FRIDAY)["reviews_today"] == 2
    assert DailyReviewQueue.objects.get().offered == 2

    session_at(owner, FRIDAY, subtopic=subtopic)

    new = Flashcard.objects.exclude(id__in=due).order_by("id").values_list("id", flat=True)
    assert queue_ids(owner, FRIDAY) == [*new, *due]
    assert open_home(owner, now=FRIDAY)["reviews_today"] == 10
    assert DailyReviewQueue.objects.get().offered == 10


def test_a_review_cap_below_5_is_the_cap_of_a_return_session_too(owner, subtopic):
    session_at(owner, MONDAY, subtopic=subtopic)
    settings = Settings.load(owner)
    settings.review_cap, settings.new_card_cap = 3, 3
    settings.save()
    due = make_due(8, now=FRIDAY)

    picked = queue_ids(owner, FRIDAY)
    assert picked == due[:4:-1]

    for card in Flashcard.objects.filter(id__in=picked):
        rate_card(card, "good", now=FRIDAY, enable_fuzzing=False)

    # Five reviews will never come, and with the day's cap spent it holds nothing back (D-082).
    assert in_return_session(owner, now=FRIDAY) is True
    assert review_cap_today(owner, now=FRIDAY) is None
    assert queue_ids(owner, FRIDAY) == []


def test_a_card_missed_in_a_return_session_does_not_bring_its_hold_back(owner, subtopic):
    session_at(owner, MONDAY, subtopic=subtopic)
    (due,) = make_due(1, now=FRIDAY)
    new = Flashcard.objects.exclude(id=due).order_by("id").values_list("id", flat=True)
    assert queue_ids(owner, FRIDAY) == [due]

    # Rated "Errei", it is due again within the hour: a same-day repeat, never one of the day's
    # count (D-022), so it is not a review the return session still has to offer.
    rate_card(Flashcard.objects.get(pk=due), "again", now=FRIDAY, enable_fuzzing=False)
    later = FRIDAY + timedelta(hours=1)

    assert review_cap_today(owner, now=later) is None
    assert queue_ids(owner, later) == [due, *new]
    assert open_home(owner, now=later)["reviews_today"] == 9


def test_every_screen_follows_once_a_return_session_has_no_review_left(owner, subtopic, client):
    now = timezone.now()
    session_at(owner, now - timedelta(days=4), subtopic=subtopic)
    track = Track.objects.create(owner=owner, name="Back-end")
    Step.objects.create(track=track, concept=subtopic.concept)
    # The only card due lives in another subtopic; the fixture's ten are new and wait (D-078).
    other = Subtopic.objects.create(concept=subtopic.concept, name="Herança")
    due = create_manual_card(front="Frente", back="Verso", subtopic=other)
    for at in (now - timedelta(days=60), now - timedelta(days=60) + timedelta(minutes=10)):
        rate_card(due, "good", now=at, enable_fuzzing=False)

    def screens():
        home = client.post("/api/home/", content_type="application/json").json()
        marked = {s["id"] for s in client.get("/api/subtopics/").json() if s["has_cards_due"]}
        review = client.get("/api/reviews/today/").json()
        counts = [
            home["reviews_today"],
            client.get("/api/session/").json()["warmup"]["reviews"],
            client.get("/api/nav-summary/").json()["reviews_today"],
            review["count"],
            # No card was rated "Errei", so Revisões holds exactly the cards it counts.
            len(review["cards"]),
        ]
        return home, marked, counts

    assert screens()[1:] == ({other.pk}, [1, 1, 1, 1, 1])

    rate_card(due, "good", enable_fuzzing=False)

    home, marked, counts = screens()
    assert (marked, counts) == ({subtopic.pk}, [10, 10, 10, 10, 10])
    # Início is still the return session's: the point where the person stopped, no next steps.
    assert (home["return_session"], home["next_steps"], home["flagged_subtopics"]) == (True, [], [])
    assert home["resume"] == {"action": "read", **home["last_stop"]}
    assert client.get("/api/session/").json()["resume"] == home["resume"]

    # Another activity ends the return session, and the steps it held are there (D-026).
    session_at(owner, now, subtopic=subtopic)
    assert client.post("/api/home/", content_type="application/json").json()["next_steps"]


def test_home_leads_with_the_last_block_opened_and_each_tracks_next_step(owner, subtopic, client):
    other = Subtopic.objects.create(concept=subtopic.concept, name="Herança")
    start_activity(Kind.READING, owner=owner, subtopic=subtopic, block_order=0)
    start_activity(Kind.READING, owner=owner, subtopic=subtopic, block_order=1)
    track = Track.objects.create(name="Back-end")
    Step.objects.create(track=track, concept=subtopic.concept)
    Track.objects.create(name="Vazia")
    subtopic.study_status = Subtopic.StudyStatus.COMPLETED
    subtopic.save()

    home = client.post("/api/home/", content_type="application/json").json()

    assert home["last_stop"] == {
        "subtopic": subtopic.pk,
        "subtopic_name": "Encapsulamento",
        "concept_name": "Orientação a objetos",
        "block_heading": "Ideia central",
    }
    assert home["next_steps"] == [
        {
            "track_name": "Back-end",
            "concept_name": "Orientação a objetos",
            "subtopic": other.pk,
            "subtopic_name": "Herança",
        }
    ]
    # Adaptive resume moves past the completed subtopic to the next uncompleted one.
    assert home["resume"]["action"] == "next"
    assert home["resume"]["subtopic"] == other.pk
    assert home["resume"]["subtopic_name"] == "Herança"


def test_smart_resume_guides_through_reading_practice_completion_and_next_step(owner, subtopic):
    from activity.services import record_attempt
    from content.models import Block

    other = Subtopic.objects.create(concept=subtopic.concept, name="Polimorfismo")
    other.review_needed = True
    other.save()

    first = start_activity(Kind.READING, owner=owner, subtopic=subtopic, block_order=0)
    complete_activity(first)
    home = open_home(owner)
    assert home["resume"]["action"] == "read"
    assert home["resume"]["subtopic"] == subtopic.pk
    assert [f["id"] for f in home["flagged_subtopics"]] == [other.pk]

    for blk in Block.objects.filter(content__subtopic=subtopic, read_at=None):
        complete_activity(
            start_activity(Kind.READING, owner=owner, subtopic=subtopic, block_order=blk.order)
        )
    home = open_home(owner)
    assert home["resume"]["action"] == "practice"
    assert home["resume"]["subtopic"] == subtopic.pk

    explanation = start_activity(Kind.EXPLANATION, owner=owner, subtopic=subtopic)
    record_attempt(explanation, text="Esconde o estado interno.", self_assessment="right")
    home = open_home(owner)
    assert home["resume"]["action"] == "complete"
    assert home["resume"]["subtopic"] == subtopic.pk

    # Unapproved cards on a completed subtopic stay visible while advancing to the next subtopic.
    Flashcard.objects.filter(subtopic=subtopic).update(state=Flashcard.State.PENDING)
    subtopic.study_status = Subtopic.StudyStatus.COMPLETED
    subtopic.save()
    home = open_home(owner)
    assert home["resume"]["action"] == "next"
    assert home["resume"]["subtopic"] == other.pk
    assert home["resume"]["pending_notice"] == {
        "subtopic": subtopic.pk,
        "subtopic_name": "Encapsulamento",
        "count": 10,
    }


def test_return_session_hides_flagged_subtopics_just_like_next_steps(owner, subtopic):
    subtopic.review_needed = True
    subtopic.save()
    session_at(owner, MONDAY, subtopic=subtopic)

    home = open_home(owner, now=FRIDAY)

    assert home["return_session"] is True
    assert home["flagged_subtopics"] == []


def test_return_session_resumes_only_where_diogo_stopped(owner, subtopic):
    Subtopic.objects.create(concept=subtopic.concept, name="Herança")
    session_at(owner, MONDAY, subtopic=subtopic)
    subtopic.study_status = Subtopic.StudyStatus.COMPLETED
    subtopic.save()

    home = open_home(owner, now=FRIDAY)

    # Spec 4.7: the point where he stopped and the reviews, never the next subtopic.
    assert home["return_session"] is True
    assert home["last_stop"]["subtopic"] == subtopic.pk
    assert home["resume"] == {"action": "read", **home["last_stop"]}


def test_with_nothing_to_resume_home_still_says_there_is_something_to_read(owner, subtopic):
    # Nothing read and no track: `resume` is empty here and in a new account alike (D-063).
    home = open_home(owner)
    assert (home["resume"], home["has_subtopics"]) == (None, True)

    # The same back from an absence, for someone who had only answered questions.
    session_at(owner, MONDAY, kind=Kind.OBJECTIVE)
    home = open_home(owner, now=FRIDAY)
    assert (home["return_session"], home["last_stop"]) == (True, None)
    assert (home["resume"], home["has_subtopics"]) == (None, True)


def test_resume_follows_the_last_reading_not_another_part_opened_elsewhere(owner, subtopic):
    other = Subtopic.objects.create(concept=subtopic.concept, name="Herança")
    complete_activity(start_activity(Kind.READING, owner=owner, subtopic=subtopic, block_order=0))
    start_activity(Kind.NOTEBOOK, owner=owner, subtopic=other)
    start_activity(Kind.EXPLANATION, owner=owner, subtopic=other)

    home = open_home(owner)

    assert home["last_stop"]["subtopic"] == subtopic.pk
    assert (home["resume"]["action"], home["resume"]["subtopic"]) == ("read", subtopic.pk)


def test_resume_says_all_done_only_when_nothing_is_left(owner, subtopic):
    complete_activity(start_activity(Kind.READING, owner=owner, subtopic=subtopic, block_order=0))
    subtopic.study_status = Subtopic.StudyStatus.COMPLETED
    subtopic.save()
    # A subtopic outside any track, in another concept, is still to study.
    networks = Concept.objects.create(area=subtopic.concept.area, name="Redes")
    tcp = Subtopic.objects.create(concept=networks, name="TCP")

    resume = open_home(owner)["resume"]
    assert (resume["action"], resume["subtopic"]) == ("next", tcp.pk)

    tcp.study_status = Subtopic.StudyStatus.COMPLETED
    tcp.save()
    # Every subtopic is done, but a track the finished subtopic is not on still has a concept with
    # nothing written yet.
    empty = Concept.objects.create(area=subtopic.concept.area, name="Arquitetura")
    track = Track.objects.create(name="Back-end")
    Step.objects.create(track=track, concept=empty, order=0)

    resume = open_home(owner)["resume"]
    assert resume["action"] == "prepare_concept"
    assert (resume["concept_name"], resume["area_name"]) == ("Arquitetura", "Programação")

    track.delete()
    assert open_home(owner)["resume"]["action"] == "all_done"


def warmup(reviews):
    return {"reviews": reviews, "missed": 0, "missed_next": None}


def test_the_session_warms_up_with_the_days_reviews_and_then_resumes(owner, subtopic):
    session_at(owner, MONDAY, subtopic=subtopic)

    state = session_state(owner, now=THURSDAY)

    assert state["warmup"] == warmup(10)
    assert (state["resume"]["action"], state["resume"]["subtopic"]) == ("read", subtopic.pk)


def test_without_reviews_the_session_goes_straight_to_the_focus_step(owner, subtopic):
    session_at(owner, MONDAY, subtopic=subtopic)
    Flashcard.objects.update(state=Flashcard.State.PENDING)

    state = session_state(owner, now=THURSDAY)

    assert state["warmup"] == warmup(0)
    assert (state["resume"]["action"], state["resume"]["subtopic"]) == ("read", subtopic.pk)


def test_a_return_session_warms_up_with_5_cards_and_resumes_at_the_last_stop(owner, subtopic):
    session_at(owner, MONDAY, subtopic=subtopic)
    make_due(10, now=FRIDAY)
    # Out of a return session this would hand over to the next subtopic.
    Subtopic.objects.create(concept=subtopic.concept, name="Herança")
    subtopic.study_status = Subtopic.StudyStatus.COMPLETED
    subtopic.save()

    assert session_state(owner, now=FRIDAY) == {
        "warmup": warmup(5),
        "resume": {
            "action": "read",
            "subtopic": subtopic.pk,
            "subtopic_name": "Encapsulamento",
            "concept_name": "Orientação a objetos",
            "block_heading": "Objetivo",
        },
        "studied_today": False,
    }


def test_asking_for_the_session_records_nothing_and_opening_home_records_both(subtopic, client):
    state = client.get("/api/session/").json()

    assert state == {"warmup": warmup(10), "resume": None, "studied_today": False}
    assert not DailyReviewQueue.objects.exists()
    assert not SessionEvent.objects.exists()

    home = client.post("/api/home/", content_type="application/json").json()

    assert (home["warmup"], home["reviews_today"]) == (warmup(10), 10)
    assert DailyReviewQueue.objects.get().offered == 10
    assert SessionEvent.objects.get().kind == Kind.APP_OPENED
    # GET only: the session is read, never written.
    assert client.post("/api/session/", content_type="application/json").status_code == 405

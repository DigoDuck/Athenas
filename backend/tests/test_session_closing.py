"""Closing the session (spec 4.5.6, DECISIONS.md D-069, D-075, D-077): the recall, the day of
return, what was recovered today, and when the screens offer to close. Written by the agent;
`tests/acceptance/` stays Diogo's.
"""

import json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from activity.models import SessionEvent, SessionRecall
from activity.services import (
    complete_activity,
    in_return_session,
    open_home,
    session_closing,
    session_days,
    session_state,
    start_activity,
    subtopic_station,
)
from content.models import (
    Attempt,
    DailyReviewQueue,
    Flashcard,
    ObjectiveAnswer,
    ObjectiveQuestion,
    PracticeQuestion,
)
from content.parser import parse_markdown
from content.questions import bank
from content.services import (
    create_manual_card,
    import_content,
    next_review_day,
    rate_card,
    review_queue,
    reviews_today,
)
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client
from django.utils import timezone
from organization.models import Area, Concept, Settings, Subtopic
from organization.owners import owner_counts, owner_export

pytestmark = pytest.mark.django_db

Kind = SessionEvent.Kind
BAHIA = ZoneInfo("America/Bahia")
# Late at night in Bahia it is already the next day in UTC: a UTC "today" would fail here.
NOW = datetime(2026, 11, 6, 22, 30, tzinfo=BAHIA)
TODAY = date(2026, 11, 6)
TOMORROW = date(2026, 11, 7)
URL = "/api/session/recall/"


@pytest.fixture
def subtopic(owner):
    area = Area.objects.create(owner=owner, name="Programação")
    concept = Concept.objects.create(area=area, name="Orientação a objetos")
    subtopic = Subtopic.objects.create(concept=concept, name="Encapsulamento")
    import_content(subtopic, parse_markdown("## Ideia central\nEsconder o estado interno.\n"))
    return subtopic


def make_card(subtopic, *, due=None):
    """An active card: never reviewed, or reviewed once and due at `due`."""
    card = create_manual_card(front="Frente", back="Verso", subtopic=subtopic)
    if due:
        rate_card(card, "good", now=NOW - timedelta(days=30), enable_fuzzing=False)
        Flashcard.objects.filter(pk=card.pk).update(due=due)
    return card


def objective(subtopic, *answers):
    """An objective question and its answers, as (days before NOW, correct, guessed)."""
    question = ObjectiveQuestion.objects.create(
        concept=subtopic.concept, format="true_false", statement="Há estado.", key="C"
    )
    for days, correct, guessed in answers:
        ObjectiveAnswer.objects.create(
            question=question,
            choice="C" if correct else "E",
            correct=correct,
            guessed=guessed,
            answered_at=NOW - timedelta(days=days),
        )
    return question


def practice(subtopic, *attempts):
    """An open question and its attempts, as (days before NOW, self-assessment)."""
    question = PracticeQuestion.objects.create(
        subtopic=subtopic,
        label=f"P{PracticeQuestion.objects.count() + 1}",
        prompt="Por quê?",
        reference_answer="Porque sim.",
    )
    for days, result in attempts:
        Attempt.objects.create(
            subtopic=subtopic,
            kind="question",
            question=question,
            text="Resposta",
            self_assessment=result,
            created_at=NOW - timedelta(days=days),
        )
    return question


def day_of_return(owner):
    closing = session_closing(owner, now=NOW)
    return closing["return_day"], closing["return_with"]


def finish(owner, when, kind=Kind.REVIEW_SESSION, **about):
    event = start_activity(kind, owner=owner, **about)
    complete_activity(event)
    SessionEvent.objects.filter(pk=event.pk).update(started_at=when, completed_at=when)


def recall(client, text="Encapsular é esconder o estado."):
    return client.post(URL, {"text": text}, content_type="application/json")


# The recall


def test_a_recall_is_stored_for_its_owner_each_time_it_is_saved(owner, client):
    assert recall(client).status_code == 201
    assert recall(client, "Outra ideia.").status_code == 201

    assert list(SessionRecall.objects.values_list("owner", "text")) == [
        (owner.pk, "Encapsular é esconder o estado."),
        (owner.pk, "Outra ideia."),
    ]


@pytest.mark.parametrize("body", [{}, {"text": ""}, {"text": " \n "}, {"text": None}])
def test_a_recall_without_text_is_refused(client, body):
    answer = client.post(URL, body, content_type="application/json")

    assert answer.status_code == 400
    assert answer.json() == {"text": ["Escreva o que ficou de hoje antes de salvar."]}
    assert not SessionRecall.objects.exists()


def test_a_recall_has_a_limit_of_10000_characters(client):
    assert recall(client, "a" * 10_001).status_code == 400
    assert not SessionRecall.objects.exists()

    assert recall(client, "a" * 10_000).status_code == 201


def test_a_recall_is_never_listed_changed_or_deleted_through_the_api(client):
    pk = recall(client).json()["id"]

    for method in ("get", "put", "patch", "delete"):
        call = getattr(client, method)
        assert call(URL, {}, content_type="application/json").status_code == 405, method
        assert call(f"{URL}{pk}/", {}, content_type="application/json").status_code == 404, method
    assert SessionRecall.objects.get().text == "Encapsular é esconder o estado."


def test_a_recall_needs_a_sign_in(db):
    assert recall(Client()).status_code == 403
    assert not SessionRecall.objects.exists()


def test_the_owner_comes_from_the_session_and_nobody_else_sees_the_recall(owner, client):
    bruno = get_user_model().objects.create_user("bruno")
    client.post(URL, {"text": "Só meu.", "owner": bruno.pk}, content_type="application/json")
    browser = Client()
    browser.force_login(bruno)

    assert SessionRecall.objects.get().owner == owner
    assert client.get("/api/session/closing/").json()["recalled_today"] is True
    assert browser.get("/api/session/closing/").json()["recalled_today"] is False
    assert owner_counts(bruno) == {}
    assert "Só meu." not in owner_export(bruno)


def test_the_recall_is_in_the_export_and_the_counts_and_leaves_with_the_account(owner, client):
    bruno = get_user_model().objects.create_user("bruno")
    SessionRecall.objects.create(owner=bruno, text="Do Bruno.")
    recall(client)

    rows = [r for r in json.loads(owner_export(owner)) if r["model"] == "activity.sessionrecall"]
    assert [r["fields"]["text"] for r in rows] == ["Encapsular é esconder o estado."]
    assert owner_counts(owner) == {"activity.SessionRecall": 1}

    call_command("delete_owner", owner.username, "--confirm")

    assert [r.text for r in SessionRecall.objects.all()] == ["Do Bruno."]


def test_a_day_with_only_a_recall_is_not_a_day_of_use(owner, client):
    recall(client)

    assert not SessionEvent.objects.exists()
    assert session_days(owner) == set()
    assert session_state(owner)["studied_today"] is False


def test_a_recall_does_not_end_a_return_session(owner):
    finish(owner, NOW - timedelta(days=5))
    SessionRecall.objects.create(owner=owner, text="Lembrei.", created_at=NOW)

    assert in_return_session(owner, now=NOW) is True


# The day of return


def test_a_card_left_out_by_the_cap_returns_tomorrow_with_its_date_untouched(owner, subtopic):
    past = NOW - timedelta(days=9)
    cards = [make_card(subtopic, due=past) for _ in range(3)]
    Settings.objects.update_or_create(owner=owner, defaults={"review_cap": 1, "new_card_cap": 0})
    seen = cards[0]
    rate_card(seen, "good", now=NOW, enable_fuzzing=False)
    Flashcard.objects.filter(pk=seen.pk).update(due=NOW + timedelta(days=6))
    assert reviews_today(owner, now=NOW) == 0

    assert next_review_day(owner, now=NOW) == TOMORROW
    assert set(Flashcard.objects.exclude(pk=seen.pk).values_list("due", flat=True)) == {past}


def test_new_cards_waiting_for_their_cap_return_tomorrow(owner, subtopic):
    make_card(subtopic, due=NOW + timedelta(days=6))
    make_card(subtopic)

    assert next_review_day(owner, now=NOW) == TOMORROW
    # Nothing is due tomorrow, so the new card has room (D-078).
    assert reviews_today(owner, now=NOW + timedelta(days=1)) == 1


def test_a_pile_that_holds_the_new_cards_still_returns_tomorrow(owner, subtopic):
    due = {make_card(subtopic, due=NOW - timedelta(days=9)).pk for _ in range(2)}
    make_card(subtopic)
    Settings.objects.update_or_create(owner=owner, defaults={"review_cap": 1})

    assert next_review_day(owner, now=NOW) == TOMORROW
    (tomorrow,) = review_queue(owner, now=NOW + timedelta(days=1))
    assert tomorrow.pk in due


def test_new_cards_have_no_day_when_the_person_takes_none(owner, subtopic):
    make_card(subtopic)
    Settings.objects.update_or_create(owner=owner, defaults={"new_card_cap": 0})
    assert next_review_day(owner, now=NOW) is None

    make_card(subtopic, due=NOW + timedelta(days=6))
    assert next_review_day(owner, now=NOW) == date(2026, 11, 12)

    # The cap of 0 is this person's only: someone else's new card still waits for tomorrow.
    bruno = get_user_model().objects.create_user("bruno")
    area = Area.objects.create(owner=bruno, name="Inglês")
    theirs = Concept.objects.create(area=area, name="Verbos")
    create_manual_card(front="F", back="V", concept=theirs)
    assert next_review_day(bruno, now=NOW) == TOMORROW


@pytest.mark.parametrize(
    ("due", "day"),
    [
        (NOW - timedelta(days=9), TOMORROW),
        (NOW + timedelta(minutes=10), TOMORROW),  # today in Bahia, tomorrow in UTC
        (datetime(2026, 11, 7, 23, 59, tzinfo=BAHIA), TOMORROW),
        (datetime(2026, 11, 8, 0, 0, tzinfo=BAHIA), date(2026, 11, 8)),
    ],
)
def test_the_day_of_return_is_the_earliest_due_day_and_always_after_today(
    owner, subtopic, due, day
):
    make_card(subtopic, due=due)
    make_card(subtopic, due=NOW + timedelta(days=40))

    assert next_review_day(owner, now=NOW) == day


def test_the_day_of_return_is_a_day_whose_queue_has_a_card(owner, subtopic):
    make_card(subtopic, due=NOW + timedelta(days=6))
    day = next_review_day(owner, now=NOW)

    noon = datetime(day.year, day.month, day.day, 12, tzinfo=BAHIA)
    assert reviews_today(owner, now=noon) == 1
    assert reviews_today(owner, now=noon - timedelta(days=1)) == 0


def noon_of(day):
    return datetime(day.year, day.month, day.day, 12, tzinfo=BAHIA)


def test_a_day_of_return_with_questions_shows_them_after_the_absence(owner, subtopic):
    # A first right answer comes back in 21 days. Followed to the letter, that day opens as a
    # return session, and one with no review holds nothing back (D-082).
    finish(owner, NOW)
    question = objective(subtopic, (0, True, False))
    day, kinds = day_of_return(owner)
    assert (day, kinds) == (date(2026, 11, 27), ["questions"])

    for when in (noon_of(day), noon_of(day) + timedelta(days=1)):
        assert in_return_session(owner, now=when) is True
        assert session_state(owner, now=when)["warmup"]["missed"] == 1
        assert open_home(owner, now=when)["warmup"]["missed"] == 1
        assert list(bank(owner, state="refazer", now=when)) == [question]


def test_on_a_day_of_return_the_questions_follow_the_last_review(owner, subtopic):
    finish(owner, NOW)
    card = make_card(subtopic, due=NOW + timedelta(days=7))
    practice(subtopic, (0, "partial"))
    day, kinds = day_of_return(owner)
    assert (day, kinds) == (date(2026, 11, 13), ["reviews", "questions"])

    def warmup():
        state = session_state(owner, now=noon_of(day))["warmup"]
        return state["reviews"], state["missed"]

    # While the return session has a review, only that: redoing a question would end it (D-026).
    assert warmup() == (1, 0)
    rate_card(card, "good", now=noon_of(day), enable_fuzzing=False)
    # One review does not end it, and it has no other left to protect.
    assert in_return_session(owner, now=noon_of(day)) is True
    assert warmup() == (0, 1)


def test_a_return_session_with_no_review_takes_the_new_cards(owner, subtopic):
    # Someone with only cards, back after days away: nothing is due, so nothing can end the return
    # session, and the new cards must not wait for it forever (D-082).
    finish(owner, NOW - timedelta(days=5))
    make_card(subtopic)
    make_card(subtopic, due=NOW + timedelta(days=300))

    for when in (NOW, NOW + timedelta(days=1), NOW + timedelta(days=30)):
        assert in_return_session(owner, now=when) is True
        assert session_state(owner, now=when)["warmup"]["reviews"] == 1
        # The day the closing names is a day whose queue has a card.
        day = session_closing(owner, now=when)["return_day"]
        assert day == timezone.localdate(when) + timedelta(days=1)
        assert session_state(owner, now=noon_of(day))["warmup"]["reviews"] == 1


def test_without_an_active_card_of_ones_own_there_is_no_day_of_return(owner, subtopic):
    pending = make_card(subtopic, due=NOW - timedelta(days=1))
    Flashcard.objects.filter(pk=pending.pk).update(state=Flashcard.State.PENDING)
    bruno = get_user_model().objects.create_user("bruno")
    area = Area.objects.create(owner=bruno, name="Inglês")
    theirs = Concept.objects.create(area=area, name="Verbos")
    create_manual_card(front="F", back="V", concept=theirs)

    assert next_review_day(owner, now=NOW) is None
    assert next_review_day(bruno, now=NOW) == TOMORROW


@pytest.mark.parametrize(
    ("answers", "day"),
    [
        ([(0, False, False)], TOMORROW),
        ([(9, False, False)], TOMORROW),  # it waits since long ago, and no date is before tomorrow
        ([(9, False, False), (0, True, False)], date(2026, 11, 13)),
        ([(0, True, False)], date(2026, 11, 27)),
        ([(21, True, False), (0, True, False)], None),  # firm
        ([], None),
    ],
)
def test_a_question_alone_has_a_day_of_return(owner, subtopic, answers, day):
    objective(subtopic, *answers)

    assert day_of_return(owner) == (day, ["questions"] if day else [])


def test_the_day_of_return_is_the_earlier_of_cards_and_questions(owner, subtopic):
    make_card(subtopic, due=NOW + timedelta(days=7))
    assert day_of_return(owner) == (date(2026, 11, 13), ["reviews"])

    practice(subtopic, (0, "right"))  # later than the card
    assert day_of_return(owner) == (date(2026, 11, 13), ["reviews"])

    partial = practice(subtopic, (0, "partial"))  # the same day
    assert day_of_return(owner) == (date(2026, 11, 13), ["reviews", "questions"])

    practice(subtopic, (6, "partial"))  # earlier than the card
    assert day_of_return(owner) == (TOMORROW, ["questions"])

    # What left Prática or the bank, or is someone else's, brings nobody back.
    PracticeQuestion.objects.exclude(pk=partial.pk).update(archived=True)
    question = objective(subtopic, (0, False, False))
    ObjectiveQuestion.objects.filter(pk=question.pk).update(status="reported")
    assert day_of_return(owner) == (date(2026, 11, 13), ["reviews", "questions"])
    bruno = get_user_model().objects.create_user("bruno")
    assert day_of_return(bruno) == (None, [])


# What was recovered today (D-077)


def test_recovered_today_counts_the_questions_missed_the_last_time_and_right_today(owner, subtopic):
    def recovered():
        return session_closing(owner, now=NOW)["recovered_today"]

    objective(subtopic, (3, False, False))  # not answered today
    objective(subtopic, (0, True, False))  # no earlier answer
    objective(subtopic, (3, False, False), (0, True, True))  # a guess
    objective(subtopic, (0, False, False), (0, True, False))  # missed today only
    practice(subtopic, (3, "wrong"), (0, "partial"))
    practice(subtopic, (3, "partial"), (0, "right"))  # on step 2
    objective(subtopic, (3, False, False), (2, True, False), (0, True, False))  # recovered before
    assert recovered() == 0

    objective(subtopic, (3, True, True), (0, True, False))
    question = objective(subtopic, (3, False, False), (0, True, False))
    assert recovered() == 2
    practice(subtopic, (3, "wrong"), (0, "right"), (0, "right"))
    assert recovered() == 3

    ObjectiveAnswer.objects.create(
        question=question, choice="E", correct=False, answered_at=NOW + timedelta(minutes=1)
    )
    assert recovered() == 2
    bruno = get_user_model().objects.create_user("bruno")
    assert session_closing(bruno, now=NOW)["recovered_today"] == 0


# The closing screen and when it is offered


def test_the_closing_has_the_day_the_next_step_and_nothing_else(owner, subtopic):
    make_card(subtopic, due=NOW + timedelta(days=6))
    SessionRecall.objects.create(owner=owner, text="Ontem.", created_at=NOW - timedelta(days=1))
    start_activity(Kind.READING, owner=owner, subtopic=subtopic, block_order=0)

    closing = session_closing(owner, now=NOW)
    assert (closing["next"]["action"], closing["next"]["subtopic"]) == ("read", subtopic.pk)
    assert closing == {
        "return_day": date(2026, 11, 12),
        "return_tomorrow": False,
        "return_with": ["reviews"],
        "recovered_today": 0,
        "next": session_state(owner, now=NOW)["resume"],
        "recalled_today": False,
    }

    SessionRecall.objects.create(owner=owner, text="Hoje.", created_at=NOW)
    assert session_closing(owner, now=NOW)["recalled_today"] is True


def test_in_a_return_session_the_next_step_is_where_the_person_stopped(owner, subtopic):
    finish(owner, NOW - timedelta(days=5), Kind.READING, subtopic=subtopic, block_order=0)
    Subtopic.objects.filter(pk=subtopic.pk).update(study_status=Subtopic.StudyStatus.COMPLETED)
    day_after = NOW - timedelta(days=4)

    assert session_closing(owner, now=day_after)["next"]["action"] == "all_done"
    back = session_closing(owner, now=NOW)["next"]
    assert (back["action"], back["subtopic"]) == ("read", subtopic.pk)


def test_the_closing_endpoint_writes_nothing(owner, subtopic, client):
    make_card(subtopic)
    before = owner_export(owner)

    answer = client.get("/api/session/closing/")

    tomorrow = timezone.localdate() + timedelta(days=1)
    assert answer.json()["return_day"] == tomorrow.isoformat()
    assert owner_export(owner) == before
    assert not DailyReviewQueue.objects.exists()
    assert (
        client.post("/api/session/closing/", {}, content_type="application/json").status_code == 405
    )


def test_studied_today_needs_an_activity_completed_today(owner):
    # Opening the home screen and starting something are not studying yet.
    assert open_home(owner)["studied_today"] is False
    event = start_activity(Kind.REVIEW_SESSION, owner=owner)
    assert open_home(owner)["studied_today"] is False

    complete_activity(event)

    assert open_home(owner)["studied_today"] is True
    assert session_state(owner)["studied_today"] is True
    assert session_state(owner, now=timezone.now() + timedelta(days=1))["studied_today"] is False


def test_studied_today_follows_the_bahia_day(owner):
    # NOW is 22:30 in Bahia, already the next day in UTC.
    finish(owner, NOW - timedelta(hours=3))

    assert session_state(owner, now=NOW)["studied_today"] is True
    assert open_home(owner, now=NOW)["studied_today"] is True
    assert session_state(owner, now=NOW + timedelta(hours=2))["studied_today"] is False


def test_a_subtopic_screen_knows_whether_today_had_study(owner, subtopic):
    # A completed subtopic leads with closing the session only on a day with study.
    assert subtopic_station(subtopic, owner)["studied_today"] is False

    complete_activity(start_activity(Kind.REVIEW_SESSION, owner=owner))

    assert subtopic_station(subtopic, owner)["studied_today"] is True

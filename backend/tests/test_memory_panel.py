"""The memory panel (spec 4.12, DECISIONS.md D-086): firm items, completed subtopics and days of
study, none of them cut by a calendar.

Written by the agent; `tests/acceptance/` stays Diogo's.
"""

from datetime import date, timedelta

import pytest
from activity.memory import memory_panel
from activity.models import SessionEvent
from activity.services import session_days
from content.models import Flashcard, ReviewLog
from content.questions import report
from django.apps import apps
from django.contrib.auth import get_user_model
from organization.models import Area, Concept, Settings, Subtopic
from organization.services import reopen_subtopic
from test_missed import MONDAY, concept_of, day, objective, practice

pytestmark = pytest.mark.django_db

EMPTY = {
    "firm": {"total": 0, "questions": 0, "cards": 0},
    "completed": {"subtopics": 0, "concepts": 0},
    "study_days": {"total": 0, "since": None},
    "areas": [],
}


@pytest.fixture
def ana():
    return get_user_model().objects.create_user("ana")


def card(owner, *ratings, state="active"):
    """A manual card and its ratings, as (when, rating)."""
    flashcard = Flashcard.objects.create(
        concept=concept_of(owner), origin="manual", front="F", back="V", state=state
    )
    for when, rating in ratings:
        ReviewLog.objects.create(flashcard=flashcard, rating=rating, reviewed_at=when)
    return flashcard


def subtopic(owner, name, status="completed", area="Português", concept="Crase"):
    area = Area.objects.get_or_create(owner=owner, name=area)[0]
    concept = Concept.objects.get_or_create(area=area, name=concept)[0]
    return Subtopic.objects.create(concept=concept, name=name, study_status=status)


def studied(owner, when):
    event = SessionEvent.objects.create(owner=owner, kind="review_session")
    SessionEvent.objects.filter(pk=event.pk).update(started_at=when, completed_at=when)


def firm(owner):
    counts = memory_panel(owner)["firm"]
    assert counts["total"] == counts["questions"] + counts["cards"]
    return counts["questions"], counts["cards"]


def test_a_question_right_on_three_different_days_is_firm_whatever_time_passes_between(ana):
    objective(ana, *[(day(n), True) for n in (0, 1, 400)])
    practice(ana, *[(day(n), "right") for n in (0, 30, 60)])
    objective(ana, (day(0), True), (day(1), True))

    assert firm(ana) == (2, 0)


def test_three_right_answers_on_one_day_count_as_one_day(ana):
    minutes = [MONDAY + timedelta(minutes=n) for n in range(3)]
    objective(ana, *[(when, True) for when in minutes])
    practice(ana, *[(when, "right") for when in minutes])

    assert firm(ana) == (0, 0)


def test_a_guess_a_partial_and_a_miss_later_the_same_day_are_not_right_days(ana):
    right = [(day(0), True), (day(1), True)]
    objective(ana, *right, (day(2), True, True))
    objective(ana, *right, (day(2), True), (day(2) + timedelta(hours=1), False))
    practice(ana, (day(0), "right"), (day(1), "right"), (day(2), "partial"))

    assert firm(ana) == (0, 0)


def test_a_question_no_longer_offered_leaves_the_count(ana):
    reported = objective(ana, *[(day(n), True) for n in range(3)])
    assert firm(ana) == (1, 0)

    # "Gabarito errado", as the person does it on the screen.
    report(reported)
    objective(ana, *[(day(n), True) for n in range(3)], status="contested")
    practice(ana, *[(day(n), "right") for n in range(3)], archived=True)
    practice(ana, *[(day(n), "right") for n in range(3)], reference_answer="")

    assert firm(ana) == (0, 0)


def test_a_card_recalled_first_on_three_different_days_is_firm(ana):
    card(ana, (day(0), "good"), (day(1), "again"), (day(5), "hard"), (day(300), "good"))

    assert firm(ana) == (0, 1)


def test_a_same_day_repeat_of_a_card_adds_no_day(ana):
    later = timedelta(minutes=10)
    card(ana, (day(0), "good"), (day(0) + later, "good"), (day(1), "good"))
    card(ana, (day(0), "good"), (day(1), "good"), (day(2), "again"), (day(2) + later, "good"))
    # The first rating stands: missing the repeat does not take the day away.
    card(ana, (day(0), "good"), (day(1), "good"), (day(2), "good"), (day(2) + later, "again"))

    assert firm(ana) == (0, 1)


def test_a_card_suspended_leaves_the_count(ana):
    flashcard = card(ana, *[(day(n), "good") for n in range(3)])
    assert firm(ana) == (0, 1)

    flashcard.state = Flashcard.State.SUSPENDED
    flashcard.save()

    assert firm(ana) == (0, 0)


def test_the_days_of_a_card_turn_at_the_persons_hour(ana):
    # 01:00 of the day after is still the evening before for who turns the day at 4h.
    night = MONDAY.replace(hour=1) + timedelta(days=3)
    card(ana, (day(0), "good"), (day(2), "good"), (night, "good"))
    assert firm(ana) == (0, 1)

    Settings.objects.create(owner=ana, day_start_hour=4)

    assert firm(ana) == (0, 0)


def test_the_days_of_study_are_every_day_since_the_first_one(ana):
    for when in (day(0), day(0) + timedelta(hours=2), day(90), day(400)):
        studied(ana, when)
    SessionEvent.objects.create(owner=ana, kind="review_session")  # started, never completed

    days = memory_panel(ana)["study_days"]

    assert days == {"total": 3, "since": date(2026, 11, 2)}
    assert days["total"] == len(session_days(ana))


def test_the_days_of_study_turn_at_the_persons_hour(ana):
    Settings.objects.create(owner=ana, day_start_hour=4)
    studied(ana, MONDAY)
    studied(ana, MONDAY.replace(hour=1) + timedelta(days=1))

    assert memory_panel(ana)["study_days"] == {"total": 1, "since": date(2026, 11, 2)}


def test_a_reopened_subtopic_leaves_the_count_and_its_concept_with_it(ana):
    first = subtopic(ana, "Regra geral")
    subtopic(ana, "Casos proibidos")
    subtopic(ana, "Vírgula", status="in_progress", concept="Pontuação")
    assert memory_panel(ana)["completed"] == {"subtopics": 2, "concepts": 1}

    reopen_subtopic(first)

    assert memory_panel(ana)["completed"] == {"subtopics": 1, "concepts": 0}


def test_the_areas_come_by_name_and_only_with_something_in_them(ana):
    subtopic(ana, "Laços", area="direito", concept="Python")
    subtopic(ana, "Funções", area="direito", concept="Python")
    subtopic(ana, "Phrasal verbs", status="in_progress", area="Inglês", concept="Verbos")
    objective(ana, *[(day(n), True) for n in range(3)])
    practice(ana, *[(day(n), "right") for n in range(3)])
    card(ana, *[(day(n), "good") for n in range(3)])
    in_subtopic = card(ana, *[(day(n), "good") for n in range(3)])
    in_subtopic.concept, in_subtopic.subtopic = None, Subtopic.objects.get(name="Laços")
    in_subtopic.save()

    rows = [(a["name"], a["firm"], a["subtopics"]) for a in memory_panel(ana)["areas"]]

    # A capital letter does not put a name first.
    assert rows == [("direito", 1, 2), ("Português", 3, 0)]


def test_the_page_writes_nothing_and_shows_only_the_persons_own_numbers(ana, client):
    objective(ana, *[(day(n), True) for n in range(3)])
    practice(ana, *[(day(n), "right") for n in range(3)])
    card(ana, *[(day(n), "good") for n in range(3)])
    subtopic(ana, "Casos proibidos")
    studied(ana, MONDAY)
    bruno = get_user_model().objects.create_user("bruno")
    models = [
        m
        for label in ("organization", "content", "activity")
        for m in apps.get_app_config(label).get_models()
    ]
    before = {m: m.objects.count() for m in models}

    client.force_login(bruno)
    assert client.get("/api/memory/").json() == EMPTY
    client.force_login(ana)
    assert client.get("/api/memory/").json() == {
        "firm": {"total": 3, "questions": 2, "cards": 1},
        "completed": {"subtopics": 1, "concepts": 0},
        "study_days": {"total": 1, "since": "2026-11-02"},
        "areas": [
            {"id": Area.objects.get(owner=ana).pk, "name": "Português", "firm": 3, "subtopics": 1}
        ],
    }

    assert {m: m.objects.count() for m in models} == before


def test_the_number_of_queries_does_not_grow_with_the_items(ana, django_assert_max_num_queries):
    for n in range(8):
        objective(ana, *[(day(d), True) for d in range(3)])
        card(ana, *[(day(d), "good") for d in range(3)])
        subtopic(ana, f"Subtema {n}", concept=f"Conceito {n}")

    # Four of them read the person's day rule (organization.days).
    with django_assert_max_num_queries(12):
        memory_panel(ana)

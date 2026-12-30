"""The profile page: level per concept and days of study (spec 4.12, DECISIONS.md D-088).

Written by the agent; `tests/acceptance/` stays Diogo's.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from activity.models import SessionEvent
from activity.profile import level, profile
from content.models import (
    Attempt,
    Flashcard,
    ObjectiveAnswer,
    ObjectiveQuestion,
    PracticeQuestion,
    ReviewLog,
)
from django.contrib.auth import get_user_model
from organization.models import Area, Concept, Subtopic

pytestmark = pytest.mark.django_db

BAHIA = ZoneInfo("America/Bahia")
NOW = datetime(2026, 12, 30, 10, 0, tzinfo=BAHIA)  # a Wednesday


def ago(days, hour=10):
    return NOW.replace(hour=hour) - timedelta(days=days)


def concept(name="Funções", area="Programação", **owner):
    return Concept.objects.create(area=Area.objects.get_or_create(name=area, **owner)[0], name=name)


def objective(concept, *results, status="active"):
    """One question; each result is (days ago, right) or (days ago, right, hour)."""
    question = ObjectiveQuestion.objects.create(
        concept=concept, format="true_false", statement="Item.", key="C", status=status
    )
    for days, right, *hour in results:
        ObjectiveAnswer.objects.create(
            question=question, choice="C", correct=right, answered_at=ago(days, *hour)
        )
    return question


def only(owner):
    (row,) = profile(owner, now=NOW)["concepts"]
    return row


def counts(row):
    return row["answered"], row["right"], row["firm"]


@pytest.mark.parametrize(
    "answered, right, firm, expected",
    [
        (4, 4, 4, None),
        (5, 2, 0, "starting"),
        (5, 3, 0, "building"),
        (1000, 599, 0, "starting"),
        (1000, 799, 1000, "building"),
        (5, 4, 2, "steady"),
        (5, 4, 3, "firm"),
        (6, 5, 3, "firm"),
        (5, 2, 5, "starting"),
    ],
)
def test_level_follows_the_last_answers_and_the_firm_items(answered, right, firm, expected):
    assert level(answered, right, firm) == expected


def test_the_last_day_decides_whether_an_item_is_right_and_a_miss_lowers_it(owner):
    subject = concept()
    for _ in range(4):
        objective(subject, (9, False), (2, True))
    objective(subject, (9, True), (2, False))
    row = only(owner)
    assert counts(row) == (5, 4, 0)
    assert row["level"] == "steady"


def test_the_first_answer_of_a_bahia_day_counts(owner):
    subject = concept()
    objective(subject, (1, False, 9), (1, True, 11))
    # 23:30 in Bahia is the next day in UTC, and still the same day here.
    objective(subject, (1, True, 9), (1, False, 23))
    assert counts(only(owner)) == (2, 1, 0)


def test_an_item_is_firm_after_three_different_days_right(owner):
    subject = concept()
    objective(subject, (9, True), (5, True), (1, True))
    objective(subject, (9, True), (5, True), (5, True, 12))
    objective(subject, (9, True), (5, True), (3, True), (1, False))
    assert counts(only(owner)) == (3, 2, 2)
    assert profile(owner, now=NOW)["totals"]["firm_items"] == 2


def test_open_questions_and_cards_count_beside_the_objective_ones(owner):
    subject = concept()
    subtopic = Subtopic.objects.create(concept=subject, name="Parâmetros", level="especialista")
    for n, result in enumerate(["right", "partial", "wrong"]):
        question = PracticeQuestion.objects.create(
            subtopic=subtopic, label=f"P{n}", prompt="?", reference_answer="R"
        )
        Attempt.objects.create(
            subtopic=subtopic, kind="question", question=question, self_assessment=result
        )
    # "Explicar com minhas palavras" repeats no item, so it has nothing to compare with.
    Attempt.objects.create(subtopic=subtopic, kind="explanation", self_assessment="right")
    on_subtopic = {"subtopic": subtopic, "label": "C1"}
    on_concept = {"concept": subject, "origin": "manual"}
    for place, rating in [(on_subtopic, "hard"), (on_concept, "again")]:
        card = Flashcard.objects.create(state="active", front="F", back="V", **place)
        ReviewLog.objects.create(flashcard=card, rating=rating)
    row = only(owner)
    # Right: the open question rated right and the card recalled with effort.
    assert counts(row) == (5, 2, 0)
    # The level of the material (spec 3.2) stays out of it.
    assert row["level"] == "starting"


def test_what_is_no_longer_offered_leaves_the_count_and_an_unanswered_concept_has_no_row(owner):
    subject = concept()
    subtopic = Subtopic.objects.create(concept=subject, name="Parâmetros")
    objective(subject, (1, True), status="reported")
    archived = PracticeQuestion.objects.create(
        subtopic=subtopic, label="P1", prompt="?", reference_answer="R", archived=True
    )
    Attempt.objects.create(
        subtopic=subtopic, kind="question", question=archived, self_assessment="right"
    )
    card = Flashcard.objects.create(subtopic=subtopic, label="C1", state="suspended")
    ReviewLog.objects.create(flashcard=card, rating="good")
    assert profile(owner, now=NOW)["concepts"] == []


def test_concepts_come_by_area_and_name_never_by_level(owner):
    for name, area in [("Verbos", "inglês"), ("Laços", "Programação"), ("Artigos", "inglês")]:
        objective(concept(name, area), (1, True))
    rows = profile(owner, now=NOW)["concepts"]
    assert [row["name"] for row in rows] == ["Artigos", "Verbos", "Laços"]


def test_days_count_completed_activities_on_bahia_days(owner):
    def event(moment, kind="reading", done=True):
        SessionEvent.objects.create(
            kind=kind, started_at=moment, completed_at=moment if done else None
        )

    event(ago(0))
    event(ago(1).replace(hour=23, minute=30))
    event(ago(1), kind="objective")
    event(ago(3), done=False)
    event(ago(4), kind="app_opened", done=False)
    event(ago(500))
    days = profile(owner, now=NOW)["days"]
    assert days["grid"] == {"2026-12-30": 1, "2026-12-29": 2}
    assert (days["total"], days["first"]) == (3, ago(500).date())
    # 53 columns from Monday to Sunday, the last one holding today.
    assert days["start"] == date(2025, 12, 29) and days["start"].weekday() == 0
    assert days["today"] - days["start"] < timedelta(weeks=53)


def test_the_page_is_empty_for_a_new_account_and_never_shows_another_persons_study(client, owner):
    other = get_user_model().objects.create_user("bruno")
    subject = concept(owner=other)
    objective(subject, (1, True))
    Subtopic.objects.create(concept=subject, name="Parâmetros", study_status="completed")
    SessionEvent.objects.create(owner=other, kind="reading", completed_at=NOW)
    data = client.get("/api/profile/").json()
    assert data["concepts"] == []
    assert data["totals"] == {"firm_items": 0, "completed_subtopics": 0}
    assert (data["days"]["total"], data["days"]["first"], data["days"]["grid"]) == (0, None, {})


def test_the_number_of_queries_does_not_grow_with_the_history(
    client, owner, django_assert_max_num_queries
):
    for n in range(6):
        objective(concept(f"Tema {n}"), (3, True), (1, True))
    with django_assert_max_num_queries(10):
        client.get("/api/profile/")

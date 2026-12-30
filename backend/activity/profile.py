"""The profile page (spec 4.13, DECISIONS.md D-088): a level per concept, read from the answers, and
the days of study. It writes nothing."""

from collections import Counter, defaultdict
from datetime import timedelta

from content.models import Attempt, Flashcard, ObjectiveAnswer, ObjectiveQuestion, ReviewLog
from django.db.models import Count
from django.db.models.functions import Coalesce, TruncDate
from django.utils import timezone
from organization.models import Concept, Subtopic
from organization.owners import owned

from .models import SessionEvent

GRID_WEEKS = 53  # a full year, with today in the last column
MIN_ITEMS = 5  # below this, a level says more about luck than about the concept
BUILDING, STEADY = 60, 80  # percent of the items right the last time
FIRM_DAYS = 3  # an item is firm when it was right on this many different days


def profile(owner, *, now=None) -> dict:
    today = timezone.localdate(now)
    concepts = _concepts(owner)
    completed = owned(Subtopic.objects.filter(study_status=Subtopic.StudyStatus.COMPLETED), owner)
    return {
        "totals": {
            "firm_items": sum(c["firm"] for c in concepts),
            "completed_subtopics": completed.count(),
        },
        "days": _days(owner, today),
        "min_items": MIN_ITEMS,
        "concepts": concepts,
    }


def level(answered, right, firm) -> str | None:
    """Compared in whole numbers: no rounding moves a concept over a line it did not reach."""
    if answered < MIN_ITEMS:
        return None
    if 100 * right < BUILDING * answered:
        return "starting"
    if 100 * right < STEADY * answered:
        return "building"
    return "firm" if 2 * firm >= answered else "steady"


def _days(owner, today) -> dict:
    """Bahia days with a completed activity, and how many each had. Opening the app is not one."""
    counts = dict(
        SessionEvent.objects.filter(owner=owner)
        .exclude(completed_at=None)
        .annotate(day=TruncDate("completed_at"))
        .values("day")
        .annotate(activities=Count("id"))
        .values_list("day", "activities")
        .order_by("day")
    )
    start = today - timedelta(days=today.weekday(), weeks=GRID_WEEKS - 1)
    return {
        "today": today,
        "start": start,  # a Monday, as in the first column of the grid
        "first": min(counts, default=None),
        "total": len(counts),
        "grid": {day.isoformat(): n for day, n in counts.items() if day >= start},
    }


def _concepts(owner) -> list:
    """Each concept with an answer, by area and name, never by level, so nothing reads as a rank."""
    # shortcut: reads the person's whole history on each load, store each item's days when it is
    # slow.
    days = defaultdict(list)
    for kind, answers in enumerate(_answers(owner)):
        for item, concept, right in answers:
            days[concept, kind, item].append(right)
    answered, right, firm = Counter(), Counter(), Counter()
    for (concept, *_), results in days.items():
        answered[concept] += 1
        right[concept] += results[-1]
        firm[concept] += sum(results) >= FIRM_DAYS
    rows = [
        {
            "id": pk,
            "name": name,
            "area": area,
            "answered": answered[pk],
            "right": right[pk],
            "firm": firm[pk],
            "level": level(answered[pk], right[pk], firm[pk]),
        }
        for pk, name, area in Concept.objects.filter(pk__in=answered).values_list(
            "id", "name", "area__name"
        )
    ]
    return sorted(rows, key=lambda c: (c["area"].lower(), c["name"].lower()))


def _answers(owner):
    """(item, concept, right) for the first answer of each item on each Bahia day, oldest first.

    The answer shows right after each try, so a same-day repeat tests the memory of it (D-055).
    Only what is still offered counts.
    """
    objective = ObjectiveAnswer.objects.filter(question__status=ObjectiveQuestion.Status.ACTIVE)
    yield _first_of_day(
        owned(objective, owner), "question_id", "question__concept_id", "correct", "answered_at"
    )
    practice = _first_of_day(
        owned(Attempt.objects.filter(question__archived=False), owner),
        "question_id",
        "subtopic__concept_id",
        "self_assessment",
        "created_at",
    )
    right = Attempt.SelfAssessment.RIGHT
    yield ((item, concept, result == right) for item, concept, result in practice)
    reviews = _first_of_day(
        owned(ReviewLog.objects.filter(flashcard__state=Flashcard.State.ACTIVE), owner).annotate(
            card_concept=Coalesce("flashcard__concept", "flashcard__subtopic__concept")
        ),
        "flashcard_id",
        "card_concept",
        "rating",
        "reviewed_at",
    )
    # Hard counts as recalled, as in Py-FSRS and in `late_card_accuracy`.
    again = ReviewLog.Rating.AGAIN
    yield ((item, concept, rating != again) for item, concept, rating in reviews)


def _first_of_day(answers, item, concept, result, moment):
    rows = (
        answers.annotate(day=TruncDate(moment))
        .order_by(item, "day", moment, "id")
        .distinct(item, "day")
        .values_list(item, concept, result, "day")
    )
    return (row[:3] for row in rows)

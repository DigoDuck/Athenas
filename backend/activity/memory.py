"""The memory panel (spec 4.12, DECISIONS.md D-086): what stayed, in numbers no calendar cuts."""

from collections import Counter

from content.models import Flashcard, ReviewLog
from content.questions import FIRM_DAYS, firm_questions
from django.db.models.functions import Coalesce
from organization.days import day_in_sql
from organization.models import Area, Concept, Subtopic
from organization.owners import owned
from organization.services import concept_status

from .services import session_days

COMPLETED = Subtopic.StudyStatus.COMPLETED


def memory_panel(owner) -> dict:
    """The person's totals and one row per area with something in it, by name. Writes nothing."""
    questions, cards = firm_questions(owner), _firm_cards(owner)
    subtopics, concepts = Counter(), 0
    for concept in Concept.objects.filter(area__owner=owner).prefetch_related("subtopics"):
        statuses = [s.study_status for s in concept.subtopics.all()]
        subtopics[concept.area_id] += statuses.count(COMPLETED)
        concepts += concept_status(concept) == COMPLETED
    days = session_days(owner)
    areas = [
        {"id": pk, "name": name, "firm": questions[pk] + cards[pk], "subtopics": subtopics[pk]}
        for pk, name in Area.objects.filter(owner=owner).values_list("id", "name")
    ]
    return {
        "firm": {
            "total": questions.total() + cards.total(),
            "questions": questions.total(),
            "cards": cards.total(),
        },
        "completed": {"subtopics": subtopics.total(), "concepts": concepts},
        "study_days": {"total": len(days), "since": min(days, default=None)},
        "areas": sorted(
            (area for area in areas if area["firm"] or area["subtopics"]),
            key=lambda area: area["name"].lower(),
        ),
    }


def _firm_cards(owner) -> Counter:
    """How many active cards were recalled on FIRM_DAYS or more days, by area."""
    # shortcut: reads the person's whole history on each load, store each card's recalled days when
    # the page gets slow.
    # A same-day repeat comes right after the answer was shown, so the first rating is the day's.
    firsts = (
        owned(ReviewLog.objects.filter(flashcard__state=Flashcard.State.ACTIVE), owner)
        .annotate(
            day=day_in_sql(owner, "reviewed_at"),
            area=Coalesce("flashcard__concept__area", "flashcard__subtopic__concept__area"),
        )
        .order_by("flashcard_id", "day", "reviewed_at", "id")
        .distinct("flashcard_id", "day")
        .values_list("flashcard_id", "area", "rating", "day")
    )
    recalled = Counter(
        (card, area) for card, area, rating, _ in firsts if rating != ReviewLog.Rating.AGAIN
    )
    return Counter(area for (_, area), days in recalled.items() if days >= FIRM_DAYS)

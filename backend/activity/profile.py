"""The profile page (spec 4.13, DECISIONS.md D-088): the days of study and a level per theme, read
from the history. It writes nothing."""

from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import timedelta
from itertools import pairwise
from operator import itemgetter

from content.models import (
    Flashcard,
    MockExam,
    MockExamItem,
    ObjectiveAnswer,
    ObjectiveQuestion,
    PracticeQuestion,
    ReviewLog,
)
from content.questions import (
    FIRM_DAYS,
    FRESH,
    OBJECTIVE,
    OPEN,
    RIGHT,
    bank,
    day_results,
    key_shown,
)
from django.db.models import Count, OuterRef, Q
from django.db.models.functions import Coalesce
from django.utils import timezone
from organization.days import day_in_sql, day_of
from organization.models import Concept, Step, Subtopic
from organization.owners import owned

from .memory import first_ratings
from .models import SessionEvent

GRID_WEEKS = 53  # a full year, with today in the last column
MIN_ITEMS = 5  # below this, a share of right answers says more about luck than about the theme
PASSING = 80  # percent right that counts as knowing: in an assunto and in the proof
RECALLED = 3  # items right on two different days that an assunto needs for "advanced"
DEPTH = 3  # subtopics an assunto needs, all completed, before its mastery can count
MASTERY = {"answered": 10, "firm": 5, "coverage": 80}
PROOF_SIZE, PROOF_EACH = 20, 3  # questions that count in a proof, in all and from every assunto
MINUTES = 10  # of study for each subtopic a level asks completed: a floor, not a pace
PAIR_GAP = timedelta(seconds=5)  # an answer is saved within moments of its event's end
GAP = timedelta(minutes=15)  # a longer silence between two marks of activity is not study
EXAM_PACE = timedelta(minutes=2)  # a simulado left open counts this much per question at most

# What each level asks, on top of every level before it; a theme starts at "beginner".
# progress: share of the theme's subtopics completed, and never fewer than `least`;
# accuracy: percent of the items answered that were right the last time;
# coverage: percent of the theme's cards and open questions answered at least once.
LEVELS = {
    "basic": {"progress": (1, 4), "least": 1, "answered": MIN_ITEMS, "accuracy": 50},
    "intermediate": {"progress": (1, 2), "least": 3, "accuracy": 65, "coverage": 25},
    "advanced": {
        "progress": (2, 3),
        "least": 6,
        "accuracy": PASSING,
        "coverage": 50,
        "each": True,
        "recalled": True,
    },
    "expert": {"progress": (1, 1), "least": 6, "depth": True, "mastered": True, "proof": True},
}


def profile(owner, *, now=None) -> dict:
    concepts = _concepts(owner, now or timezone.now())
    themes = _themes(owner, concepts)
    placed = {c["id"] for theme in themes for c in theme["concepts"]}
    return {
        "days": _days(owner, day_of(owner, now)),
        "rules": {
            "levels": LEVELS,
            "minutes": MINUTES,
            "firm_days": FIRM_DAYS,
            "passing": PASSING,
            "recalled": RECALLED,
            "depth": DEPTH,
            "mastery": MASTERY,
            "proof_size": PROOF_SIZE,
            "proof_each": PROOF_EACH,
            "fresh_days": FRESH.days,
        },
        "themes": [theme for theme in themes if _started(theme)],
        # An assunto in no theme has facts and no level: the level belongs to the theme.
        "loose": [c for c in concepts.values() if c["id"] not in placed and _started(c)],
    }


def _started(row) -> bool:
    return bool(row["subtopics_done"] or row["answered"] or row["seconds"])


def theme_level(theme) -> tuple[str, dict | None]:
    """The highest level whose asks, and those of every level before it, are met; and what the
    next one asks."""
    reached = "beginner"
    for name, rule in LEVELS.items():
        needs = _needs(rule, theme)
        if not all(need["met"] for need in needs):
            return reached, {"level": name, "needs": needs}
        reached = name
    return reached, None


def mastered(concept) -> bool:
    """Proven mastery of an assunto: depth, all of it completed, and answers that held."""
    answered = concept["answered"]
    return (
        concept["subtopics"] >= DEPTH
        and concept["subtopics_done"] == concept["subtopics"]
        and answered >= MASTERY["answered"]
        and 100 * concept["right"] >= PASSING * answered
        and 100 * concept["material_answered"] >= MASTERY["coverage"] * concept["material"]
        and concept["firm"] >= MASTERY["firm"]
    )


def _needs(rule, theme) -> list:
    """Compared in whole numbers: no rounding moves a theme over a line it did not reach.

    `blocked` marks an ask that studying cannot meet: the theme itself lacks the material.
    """
    # An assunto with no subtopic yet is still being prepared and stays out of every ask.
    assuntos = [c for c in theme["concepts"] if c["subtopics"]]
    answered, right = theme["answered"], theme["right"]

    def need(key, have, wanted, **more):
        return {"key": key, "have": have, "need": wanted, "met": have >= wanted, **more}

    def each(key, test):
        return need(key, sum(test(c) for c in assuntos), len(assuntos))

    part, whole = rule["progress"]
    subtopics = max(rule["least"], -(-theme["subtopics"] * part // whole))  # rounded up
    needs = [
        need(
            "progress", theme["subtopics_done"], subtopics, blocked=subtopics > theme["subtopics"]
        ),
        need("minutes", theme["seconds"] // 60, MINUTES * subtopics),
    ]
    if "answered" in rule:
        needs.append(need("answered", answered, rule["answered"]))
    if "accuracy" in rule:
        met = answered > 0 and 100 * right >= rule["accuracy"] * answered
        share = 100 * right // answered if answered else 0
        needs.append({"key": "accuracy", "have": share, "need": rule["accuracy"], "met": met})
    if "coverage" in rule and theme["material"]:
        wanted = -(-theme["material"] * rule["coverage"] // 100)
        needs.append(need("coverage", theme["material_answered"], wanted))
    if "each" in rule:
        needs.append(each("each", lambda c: c["subtopics_done"] >= 1))
    if "recalled" in rule:
        needs.append(each("recalled", lambda c: c["twice"] >= RECALLED))
    if "depth" in rule:
        deep = each("depth", lambda c: c["subtopics"] >= DEPTH)
        needs.append(deep | {"blocked": not deep["met"]})
    if "mastered" in rule:
        needs.append(each("mastered", lambda c: c["mastered"]))
    if "proof" in rule:
        proof = theme["proof"]
        needs.append(
            need("proof", int(proof["passed"]), 1, blocked=not (proof["passed"] or proof["ready"]))
        )
    return needs


def _days(owner, today) -> dict:
    """The person's days with a completed activity, and how many each had. Opening the app is not
    one."""
    counts = dict(
        SessionEvent.objects.filter(owner=owner)
        .exclude(completed_at=None)
        .annotate(day=day_in_sql(owner, "completed_at"))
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


SUMMED = (
    "subtopics",
    "subtopics_done",
    "seconds",
    "answered",
    "right",
    "material",
    "material_answered",
)


def _themes(owner, concepts) -> list:
    """Each track with a step, by name, never by level, so nothing reads as a rank."""
    steps = defaultdict(list)
    for track, name, concept in (
        Step.objects.filter(track__owner=owner)
        .order_by("order", "id")
        .values_list("track_id", "track__name", "concept_id")
    ):
        steps[track, name].append(concepts[concept])
    exams = _exams(owner)
    for exam in exams:
        # The time of a simulado goes to the assuntos of its questions, by how many each had.
        for concept, share in exam["shares"].items():
            concepts[concept]["seconds"] += share
    themes = []
    for (track, name), rows in sorted(steps.items(), key=lambda item: item[0][1].lower()):
        assuntos = [c for c in rows if c["subtopics"]]
        size = max(PROOF_SIZE, PROOF_EACH * len(assuntos))
        theme = {
            "id": track,
            "name": name,
            **{key: sum(c[key] for c in rows) for key in SUMMED},
            "proof": {
                "passed": any(_passes(exam["counted"], assuntos, size) for exam in exams),
                "size": size,
                # A simulado of this size started now can pass: `start_exam` draws these first.
                "ready": _fills(assuntos, size, "fresh"),
                # The bank has the questions, and some had their key shown lately.
                "enough": _fills(assuntos, size, "objective"),
            },
            "concepts": rows,
        }
        theme["level"], theme["next"] = theme_level(theme)
        themes.append(theme)
    return themes


def _fills(assuntos, size, fact) -> bool:
    """Whether the theme's questions, counted by `fact`, are enough for a proof."""
    return (
        bool(assuntos)
        and sum(c[fact] for c in assuntos) >= size
        and all(c[fact] >= PROOF_EACH for c in assuntos)
    )


def _passes(counted, assuntos, size) -> bool:
    """A proof: enough questions of the theme that count, from every assunto, and most right."""
    inside = [counted.get(c["id"], (0, 0)) for c in assuntos]
    asked, right = (sum(column) for column in zip(*inside, strict=True)) if inside else (0, 0)
    return (
        asked >= size and 100 * right >= PASSING * asked and all(n >= PROOF_EACH for n, _ in inside)
    )


def _exams(owner) -> list:
    """Each finished simulado: per concept, the questions that count for a proof and the right
    ones; and its seconds per concept.

    Counted as `exam_result` does (a blank is wrong, a question that left the bank is out), less
    the questions whose key was shown from FRESH before it began until it ended.
    """
    shown = key_shown(
        OuterRef("question"),
        OuterRef("exam__started_at") - FRESH,
        OuterRef("exam__finished_at"),
        apart_from=OuterRef("exam"),
    )
    exams = {}
    for exam, started, finished, concept, choice, correct, reported, stale in (
        MockExamItem.objects.filter(exam__owner=owner, exam__finished_at__isnull=False)
        .annotate(stale=shown)
        .values_list(
            "exam_id",
            "exam__started_at",
            "exam__finished_at",
            "question__concept_id",
            "choice",
            "answer__correct",
            "question__reported_at",
            "stale",
        )
    ):
        entry = exams.setdefault(
            exam, {"span": finished - started, "items": Counter(), "chosen": 0, "counted": {}}
        )
        entry["items"][concept] += 1
        entry["chosen"] += bool(choice)
        # `item_counts`: an answer kept, or a blank whose question was in the bank at the end.
        counts = correct is not None or (not choice and (reported is None or reported > finished))
        if counts and not stale:
            asked, right = entry["counted"].get(concept, (0, 0))
            entry["counted"][concept] = asked + 1, right + bool(correct)
    for entry in exams.values():
        span = max(timedelta(0), min(entry["span"], EXAM_PACE * entry["chosen"])).total_seconds()
        total = entry["items"].total()
        entry["shares"] = {c: int(span * n / total) for c, n in entry["items"].items()}
    return list(exams.values())


def _concepts(owner, now) -> dict:
    """Every concept of the person with its facts, by area and name."""
    # shortcut: reads the person's whole history on each load, store each item's days when it is
    # slow.
    items = _items(owner)
    seconds = _seconds(owner)
    objective = Counter(
        bank(owner)
        .annotate(shown=key_shown(OuterRef("pk"), now - FRESH))
        .values_list("concept_id", "shown")
    )
    # The open questions Prática shows, as `day_results` reads them, and the active cards.
    material = Counter(
        owned(
            PracticeQuestion.objects.filter(archived=False).exclude(reference_answer=""), owner
        ).values_list("subtopic__concept_id", flat=True)
    )
    material.update(
        owned(Flashcard.objects.filter(state=Flashcard.State.ACTIVE), owner)
        .annotate(of=CARD_CONCEPT)
        .values_list("of", flat=True)
    )
    done = Count("subtopics", filter=Q(subtopics__study_status=Subtopic.StudyStatus.COMPLETED))
    rows = {}
    for pk, name, area, subtopics, subtopics_done in (
        owned(Concept.objects.all(), owner)
        .annotate(total=Count("subtopics"), done=done)
        .values_list("id", "name", "area__name", "total", "done")
    ):
        row = {
            "id": pk,
            "name": name,
            "area": area,
            "subtopics": subtopics,
            "subtopics_done": subtopics_done,
            "seconds": seconds[pk],
            "material": material[pk],
            "objective": objective[pk, False] + objective[pk, True],
            "fresh": objective[pk, False],
            **{key: items[key][pk] for key in ITEM_FACTS},
        }
        rows[pk] = row | {"mastered": mastered(row)}
    by_name = sorted(rows.values(), key=lambda c: (c["area"].lower(), c["name"].lower(), c["id"]))
    return {c["id"]: c for c in by_name}


ITEM_FACTS = ("answered", "right", "twice", "firm", "material_answered")
CARD_CONCEPT = Coalesce("concept", "subtopic__concept")  # a card belongs to one or the other
REVIEW_CONCEPT = Coalesce("flashcard__concept", "flashcard__subtopic__concept")


def _items(owner) -> dict:
    """Per concept, over the items still offered: how many were answered, were right on their
    last day, and were right on two and on FIRM_DAYS different days; and how many of the answered
    are cards or open questions, the theme's own material.

    A question's day is its worst answer and a guess is a miss (D-075); a card's day is its first
    rating, and one recalled with effort counts as recalled (D-086).
    """
    facts = {key: Counter() for key in ITEM_FACTS}

    def count(concept, results, material):
        right_days = sum(results)
        facts["answered"][concept] += 1
        facts["right"][concept] += results[-1]
        facts["twice"][concept] += right_days >= 2
        facts["firm"][concept] += right_days >= FIRM_DAYS
        facts["material_answered"][concept] += material

    answered = {key: days for key, (offered, days) in day_results(owner).items() if offered}
    ids = {wanted: [pk for kind, pk in answered if kind == wanted] for wanted in (OBJECTIVE, OPEN)}
    concepts = {
        OBJECTIVE: ObjectiveQuestion.objects.filter(pk__in=ids[OBJECTIVE]).values_list(
            "id", "concept_id"
        ),
        OPEN: PracticeQuestion.objects.filter(pk__in=ids[OPEN]).values_list(
            "id", "subtopic__concept_id"
        ),
    }
    for kind, rows in concepts.items():
        for pk, concept in rows:
            results = [result == RIGHT for _, result in answered[kind, pk]]
            count(concept, results, kind != OBJECTIVE)
    ratings = defaultdict(list)
    for card, concept, rating, _ in first_ratings(owner, REVIEW_CONCEPT):
        ratings[card, concept].append(rating != ReviewLog.Rating.AGAIN)
    for (_, concept), results in ratings.items():
        count(concept, results, True)
    return facts


def _seconds(owner) -> Counter:
    """Seconds of study per concept: the time between two marks of activity in a row, when it is
    GAP or less, goes to the concept of the later one. A mark is the start or the end of an
    activity.

    The length of an event alone would not do: a reading event is one section crossing the window.
    A reading, a caderno, an open question and an explanation name their subtopic. An objective
    question and a card review name nothing (D-017): the answer is saved right after its event is
    completed, in the same transaction, so each answer finds the event of its kind completed just
    before it. An event that pairs with nothing leaves no mark. A simulado's time is counted
    apart, in `_exams`: its answers, all saved as it ends, leave no mark, and its start and end are
    marks of no concept, so no stretch runs across it.
    """
    marks, unplaced = [], defaultdict(list)
    for kind, concept, started, completed in (
        SessionEvent.objects.filter(owner=owner)
        .annotate(of=Coalesce("subtopic__concept", "question__subtopic__concept"))
        .order_by("completed_at", "id")
        .values_list("kind", "of", "started_at", "completed_at")
    ):
        if concept:
            marks += [(started, concept)] + [(completed, concept)] * bool(completed)
        elif completed:
            unplaced[kind].append((completed, started))
    reviews = owned(ReviewLog.objects.all(), owner).annotate(of=REVIEW_CONCEPT)
    for kind, answers in (
        (
            SessionEvent.Kind.OBJECTIVE,
            owned(ObjectiveAnswer.objects.filter(exam_item=None), owner)
            .order_by("answered_at", "id")
            .values_list("answered_at", "question__concept_id"),
        ),
        (
            SessionEvent.Kind.REVIEW_SESSION,
            reviews.order_by("reviewed_at", "id").values_list("reviewed_at", "of"),
        ),
    ):
        ends = [completed for completed, _ in unplaced[kind]]
        taken = -1
        for moment, concept in answers:
            event = bisect_right(ends, moment) - 1
            if event > taken and moment - ends[event] < PAIR_GAP:
                marks += [(moment, concept) for moment in unplaced[kind][event]]
                taken = event
    for span in MockExam.objects.filter(owner=owner, finished_at__isnull=False).values_list(
        "started_at", "finished_at"
    ):
        marks += [(moment, None) for moment in span]
    marks.sort(key=itemgetter(0))
    seconds = Counter()
    for (before, _), (moment, concept) in pairwise(marks):
        if concept and timedelta(0) < moment - before <= GAP:
            seconds[concept] += (moment - before).total_seconds()
    return Counter({concept: int(total) for concept, total in seconds.items()})

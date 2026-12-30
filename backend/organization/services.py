"""Study status and completion (spec 4.4, DECISIONS.md D-024, D-087) and the next step
(spec 4.5.1)."""

from activity.models import SessionEvent
from content.models import Attempt, Block, PracticeQuestion
from django.db import transaction
from django.utils import timezone

from .models import Subtopic

Status = Subtopic.StudyStatus
PASSING = [Attempt.SelfAssessment.RIGHT, Attempt.SelfAssessment.PARTIAL]
CHECK_QUESTIONS = 3  # the first ones Prática offers; with fewer than two there is no check (D-087)


def knowledge_check(subtopic) -> dict:
    """ "Já conheço isto" (D-087): its questions, in order, and where it stands, read from history.
    `passed` when each first answer was right and came before the first reading finished, `failed`
    when one of those was not right, `open` while it can still pass, `none` when it cannot."""
    questions = list(
        PracticeQuestion.objects.filter(subtopic=subtopic, archived=False)
        .exclude(reference_answer="")
        .values_list("id", flat=True)[:CHECK_QUESTIONS]
    )
    if len(questions) < 2:
        return {"state": "none", "questions": []}
    readings = subtopic.events.filter(kind=SessionEvent.Kind.READING).exclude(completed_at=None)
    first_read = readings.order_by("completed_at").values_list("completed_at", flat=True).first()
    first_answers = (
        subtopic.attempts.filter(question__in=questions)
        .order_by("question_id", "created_at", "id")
        .distinct("question_id")
        .values_list("self_assessment", "created_at")
    )
    before = [rating for rating, at in first_answers if first_read is None or at < first_read]
    if any(rating != Attempt.SelfAssessment.RIGHT for rating in before):
        state = "failed"
    elif len(before) == len(questions):
        state = "passed"
    else:
        state = "open" if first_read is None else "none"
    return {"state": state, "questions": questions}


def completion_reason(subtopic) -> str | None:
    """Why completion is suggested, or None: one attempt rated right or partial, and either every
    block "read" or a passed "check" in its place (D-087); never for an empty subtopic."""
    if subtopic.study_status == Status.COMPLETED:
        return None
    blocks = Block.objects.filter(content__subtopic=subtopic)
    if not (blocks.exists() and subtopic.attempts.filter(self_assessment__in=PASSING).exists()):
        return None
    if not blocks.filter(read_at=None).exists():
        return "read"
    return "check" if knowledge_check(subtopic)["state"] == "passed" else None


def completion_suggested(subtopic) -> bool:
    return completion_reason(subtopic) is not None


@transaction.atomic
def complete_subtopic(subtopic) -> None:
    """Diogo's confirmation, the only way a suggestion becomes a status (spec 4.4.2)."""
    # The lock makes a second click wait and then see the subtopic already completed.
    locked = Subtopic.objects.select_for_update().get(pk=subtopic.pk)
    if not completion_suggested(locked):
        raise ValueError("Este subtema não está sugerido para conclusão.")
    locked.study_status = Status.COMPLETED
    locked.completed_at = timezone.now()
    locked.save(update_fields=["study_status", "completed_at"])
    subtopic.study_status = Status.COMPLETED
    subtopic.completed_at = locked.completed_at


def reopen_subtopic(subtopic) -> None:
    reopened = Subtopic.objects.filter(pk=subtopic.pk, study_status=Status.COMPLETED).update(
        study_status=Status.IN_PROGRESS, completed_at=None
    )
    if not reopened:
        raise ValueError("Só um subtema concluído pode ser reaberto.")
    subtopic.study_status = Status.IN_PROGRESS
    subtopic.completed_at = None


def concept_status(concept) -> str:
    """Derived on every read, never stored (spec 4.4.6). `.all()` reuses a prefetch."""
    statuses = {s.study_status for s in concept.subtopics.all()}
    if statuses <= {Status.NOT_STARTED}:
        return Status.NOT_STARTED
    if statuses == {Status.COMPLETED}:
        return Status.COMPLETED
    return Status.IN_PROGRESS


def next_step(track):
    """The first step whose concept is not completed, or None (spec 4.5.1)."""
    return next(
        (s for s in track.steps.all() if concept_status(s.concept) != Status.COMPLETED), None
    )


def next_for_subtopic(subtopic, owner) -> dict | None:
    """Where the reader goes next after finishing `subtopic`: sibling first, then track step."""
    from .models import Track

    siblings = list(subtopic.concept.subtopics.order_by("order", "id"))
    later = [s for s in siblings if (s.order, s.pk) > (subtopic.order, subtopic.pk)]
    earlier = [s for s in siblings if s.pk != subtopic.pk and s not in later]
    for candidate in (*later, *earlier):
        if candidate.study_status != Status.COMPLETED:
            return {
                "kind": "subtopic",
                "subtopic": candidate.pk,
                "subtopic_name": candidate.name,
                "concept_name": subtopic.concept.name,
                # Set when it only waits to be confirmed: the link then skips its reading (D-087).
                "completion_reason": completion_reason(candidate),
            }
    tracks = Track.objects.filter(owner=owner, steps__concept=subtopic.concept).prefetch_related(
        "steps__concept__area", "steps__concept__subtopics"
    )
    for track in tracks.distinct():
        steps = list(track.steps.all())
        idx = next((i for i, step in enumerate(steps) if step.concept_id == subtopic.concept_id), 0)
        ordered = [*steps[idx + 1 :], *steps[:idx]]
        for step in ordered:
            if concept_status(step.concept) == Status.COMPLETED:
                continue
            target = next(
                (s for s in step.concept.subtopics.all() if s.study_status != Status.COMPLETED),
                None,
            )
            if target:
                return {
                    "kind": "track_subtopic",
                    "track": track.pk,
                    "track_name": track.name,
                    "concept_name": step.concept.name,
                    "subtopic": target.pk,
                    "subtopic_name": target.name,
                    "completion_reason": completion_reason(target),
                }
            return {
                "kind": "track_concept",
                "track": track.pk,
                "track_name": track.name,
                "concept_id": step.concept_id,
                "concept_name": step.concept.name,
                "area_name": step.concept.area.name,
            }
    return None

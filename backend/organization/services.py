"""Study status and completion (spec 4.4, DECISIONS.md D-024) and the next step (spec 4.5.1)."""

from content.models import Attempt, Block
from django.db import transaction
from django.utils import timezone

from .models import Subtopic

Status = Subtopic.StudyStatus
PASSING = [Attempt.SelfAssessment.RIGHT, Attempt.SelfAssessment.PARTIAL]


def completion_suggested(subtopic) -> bool:
    """Every block read and one attempt rated right or partial; never for an empty subtopic."""
    if subtopic.study_status == Status.COMPLETED:
        return False
    blocks = Block.objects.filter(content__subtopic=subtopic)
    return (
        blocks.exists()
        and not blocks.filter(read_at=None).exists()
        and subtopic.attempts.filter(self_assessment__in=PASSING).exists()
    )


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

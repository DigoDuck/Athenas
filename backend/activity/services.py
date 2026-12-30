"""Session events (spec 3.2, 4.11), reading (4.4.5, 4.8.1, 4.8.4), notebook mode (4.8.2),
practice (4.8.3), review (D-025), the home screen and the closing (4.5), the day 28 metric (4.11.2)
and the support metrics (4.11.3)."""

from collections import Counter
from datetime import date, timedelta
from statistics import median

from content.models import (
    Attempt,
    Block,
    DailyReviewQueue,
    Flashcard,
    MockExam,
    MockExamItem,
    ObjectiveAnswer,
    ObjectiveQuestion,
    PracticeQuestion,
    ReviewLog,
)
from content.questions import missed_today, redo_outlook
from content.services import next_review_day, rate_card, reviews_today, reviews_today_peek
from django.db import transaction
from django.db.models import Count
from django.db.models.functions import Coalesce, TruncDate
from django.utils import timezone
from organization.days import day_in_sql, day_of, day_range
from organization.models import Concept, Settings, Subtopic, Track
from organization.owners import owned
from organization.plan import plan_text
from organization.services import (
    PASSING,
    completion_reason,
    knowledge_check,
    next_for_subtopic,
    next_step,
)

from .models import SessionEvent, SessionRecall

Kind = SessionEvent.Kind

# What each kind of event references, and nothing else (DECISIONS.md D-017).
SUBJECTS = {
    Kind.READING: {"subtopic", "block_order"},
    Kind.NOTEBOOK: {"subtopic"},
    Kind.EXPLANATION: {"subtopic"},
    Kind.QUESTION: {"question"},
    Kind.REVIEW_SESSION: set(),
    Kind.OBJECTIVE: set(),
    Kind.APP_OPENED: set(),
}


@transaction.atomic
def start_activity(kind, *, owner, subtopic=None, question=None, block_order=None) -> SessionEvent:
    subjects = {"subtopic": subtopic, "question": question, "block_order": block_order}
    given = {name for name, value in subjects.items() if value is not None}
    if given != SUBJECTS[kind]:
        expected = ", ".join(sorted(SUBJECTS[kind])) or "nada"
        raise ValueError(f"Um evento {kind} referencia: {expected}.")
    if kind == Kind.READING:
        _open_block(subtopic, block_order)
    return SessionEvent.objects.create(owner=owner, kind=kind, **subjects)


def _open_block(subtopic, order):
    if not Block.objects.filter(content__subtopic=subtopic, order=order).exists():
        raise ValueError(f"O bloco {order} não existe neste subtema.")
    # Opening any block starts the subtopic; this never moves it back (spec 4.4.5).
    started = Subtopic.objects.filter(
        pk=subtopic.pk, study_status=Subtopic.StudyStatus.NOT_STARTED
    ).update(study_status=Subtopic.StudyStatus.IN_PROGRESS)
    if started:
        subtopic.study_status = Subtopic.StudyStatus.IN_PROGRESS


def complete_activity(event, *, now=None) -> None:
    """Finishing is the one change a history row allows, and only once (DECISIONS.md D-020)."""
    if event.kind == Kind.APP_OPENED:
        raise ValueError("Abrir o app não é uma atividade para concluir.")
    now = now or timezone.now()
    with transaction.atomic():
        pending = SessionEvent.objects.filter(pk=event.pk, completed_at=None)
        if not pending.update(ended_at=now, completed_at=now):
            raise ValueError("Esta atividade já foi concluída.")
        if event.kind == Kind.READING:
            # The first read is the one kept (D-015). After a re-import since the block was
            # opened, `block_order` may name other text, so nothing is marked (D-023).
            Block.objects.filter(
                content__subtopic_id=event.subtopic_id,
                content__updated_at__lte=event.started_at,
                order=event.block_order,
                read_at=None,
            ).update(read_at=now)
    event.ended_at = event.completed_at = now


@transaction.atomic
def record_attempt(event, *, text, self_assessment) -> Attempt:
    """Saving the answer finishes its activity, so no attempt exists without a session."""
    if event.kind not in (Kind.QUESTION, Kind.EXPLANATION):
        raise ValueError("Só uma pergunta ou uma explicação recebe tentativa.")
    complete_activity(event)
    question = event.question
    return Attempt.objects.create(
        subtopic_id=question.subtopic_id if question else event.subtopic_id,
        kind=event.kind,
        question=question,
        text=text,
        self_assessment=self_assessment,
    )


@transaction.atomic
def record_review(event, *, flashcard, rating) -> ReviewLog:
    """Rating the card finishes its review event, so no review exists without a session."""
    if event.kind != Kind.REVIEW_SESSION:
        raise ValueError("Só um evento de revisão recebe a avaliação de um cartão.")
    complete_activity(event)
    # The clock can step back between the two moments, so the span is held at zero (D-070).
    duration = max(event.completed_at - event.started_at, timedelta(0))
    return rate_card(flashcard, rating, review_duration=duration // timedelta(milliseconds=1))


@transaction.atomic
def record_objective_answer(event, *, question, choice, guessed=False, now=None) -> ObjectiveAnswer:
    """Answering finishes the event, so a day with answers is a day of use (D-050)."""
    if event.kind != Kind.OBJECTIVE:
        raise ValueError("Só um evento de questão objetiva recebe uma resposta.")
    if question.status != ObjectiveQuestion.Status.ACTIVE:
        raise ValueError("Esta questão saiu do banco.")
    now = now or timezone.now()
    complete_activity(event, now=now)
    return ObjectiveAnswer.objects.create(
        question=question,
        choice=choice,
        correct=choice == question.key,
        guessed=guessed,
        answered_at=now,
    )


def _over(exam, now=None):
    return exam.finished_at is not None or (
        exam.ends_at is not None and (now or timezone.now()) >= exam.ends_at
    )


def choose_in_exam(item, choice, *, now=None) -> None:
    """A simulado's choice is a draft until the end, so it can change; history starts there."""
    with transaction.atomic():
        # The lock `finish_exam` takes: a choice is saved before the end or refused, never lost.
        if _over(MockExam.objects.select_for_update().get(pk=item.exam_id), now):
            raise ValueError("Este simulado já terminou.")
        MockExamItem.objects.filter(pk=item.pk).update(choice=choice)


def finish_exam(exam, *, now=None) -> MockExam:
    """Ends a simulado once: each chosen answer becomes an ObjectiveAnswer with its own event,
    as in the bank, so it counts for the day, Desempenho and Erradas (D-056). A question
    reported while the simulado was open is skipped and does not count. All carry the moment it
    ended, so one whose time ran out counts on that day, not on the day it is read (D-091)."""
    now = now or timezone.now()
    with transaction.atomic():
        exam = MockExam.objects.select_for_update().get(pk=exam.pk)
        if exam.finished_at is not None:
            return exam
        chosen = exam.items.select_related("question").exclude(choice="")
        for item in chosen:
            if item.question.status != ObjectiveQuestion.Status.ACTIVE:
                continue
            event = SessionEvent.objects.create(
                owner=exam.owner, kind=Kind.OBJECTIVE, started_at=now
            )
            item.answer = record_objective_answer(
                event, question=item.question, choice=item.choice, now=now
            )
            item.save(update_fields=["answer"])
        exam.finished_at = now
        exam.save(update_fields=["finished_at"])
    return exam


def expire_exam(exam, *, now=None) -> MockExam:
    """A simulado whose time ran out ends on the first read after it, as a stale run does."""
    if exam.finished_at is None and _over(exam, now):
        return finish_exam(exam, now=exam.ends_at)
    return exam


def resume_block_order(subtopic) -> int:
    """The block of the latest reading event, so closing the browser loses nothing (4.8.4)."""
    latest = subtopic.events.filter(kind=Kind.READING).order_by("-started_at", "-id").first()
    if latest is None:
        return 0
    # A re-import can leave fewer blocks than the event points at (DECISIONS.md D-017).
    last = Block.objects.filter(content__subtopic=subtopic).count() - 1
    return max(0, min(latest.block_order, last))


# What notebook mode shows, in this order, before its one practice prompt (spec Q16).
NOTEBOOK_BLOCKS = ("Objetivo", "Ideia central", "Exemplo", "Resumo para o caderno")


def notebook(subtopic) -> dict:
    """The notebook blocks that have text, the ones missing, and one question (DECISIONS.md D-036).

    Each finished copy moves one question further in Practice's order, wrapping around, so copying
    the subtopic again asks something else even when every answer stays on paper. It never looks
    at how earlier answers went (spec 2.2). None means "explain in my words".
    """
    blocks = [
        b
        for b in Block.objects.filter(content__subtopic=subtopic, kind__in=NOTEBOOK_BLOCKS)
        if b.body.strip()
    ]
    blocks.sort(key=lambda b: (NOTEBOOK_BLOCKS.index(b.kind), b.order))
    shown = {b.kind for b in blocks}
    # The same questions Practice offers, in its order, so the prompt can be answered there.
    questions = list(
        PracticeQuestion.objects.filter(subtopic=subtopic, archived=False).exclude(
            reference_answer=""
        )
    )
    copies = subtopic.events.filter(kind=Kind.NOTEBOOK).exclude(completed_at=None).count()
    return {
        "blocks": blocks,
        "missing": [kind for kind in NOTEBOOK_BLOCKS if kind not in shown],
        "question": questions[copies % len(questions)] if questions else None,
    }


def session_days(owner) -> set:
    """The person's days with at least one completed activity (spec 3.1, D-083)."""
    completed = SessionEvent.objects.filter(owner=owner).exclude(completed_at=None)
    days = completed.annotate(day=day_in_sql(owner, "completed_at"))
    return set(days.values_list("day", flat=True))


# The measurement (spec 4.11) keeps the calendar day of America/Bahia for everyone, whatever the
# person's own day is (DECISIONS.md D-083). Each line that reads one ends in "Bahia day", which is
# what `backend/tests/test_person_day.py` lets through.


def measured_days(owner) -> set:
    """Bahia calendar days with at least one completed activity, for the day 28 metric (4.11.2)."""
    completed = SessionEvent.objects.filter(owner=owner).exclude(completed_at=None)
    # TruncDate uses the current time zone, America/Bahia, never the UTC date.
    days = completed.annotate(day=TruncDate("completed_at"))  # Bahia day
    return set(days.values_list("day", flat=True))


# The day 28 window: blocks of 7 Bahia days from day 1, a block counts with 3 days of use, and a
# 2 of 4 gets blocks 5 and 6 as its one extension (DECISIONS.md D-010, D-029 and D-038). DAY_1 is
# Diogo's; a tester has their own (D-061).
DAY_1 = date(2026, 10, 17)
BLOCK_DAYS = 7
DAYS_TO_MEET = 3
BLOCKS = (1, 2, 3, 4)
EXTENSION = (5, 6)


def day28_block(number, days, *, today, day_1=DAY_1) -> dict:
    """One block, `met`, `missed` or `open`, decided as soon as the days left cannot change it."""
    start = day_1 + timedelta(days=BLOCK_DAYS * (number - 1))
    dates = [start + timedelta(days=n) for n in range(BLOCK_DAYS)]
    # Read as of `today`: a later day of use did not exist yet on that date.
    used = [day for day in dates if day in days and day <= today]
    # Today is not over, so it can still become a day of use.
    left = sum(1 for day in dates if day >= today and day not in used)
    if len(used) >= DAYS_TO_MEET:
        status = "met"
    elif len(used) + left < DAYS_TO_MEET:
        status = "missed"
    else:
        status = "open"
    return {"number": number, "start": start, "end": dates[-1], "days": used, "status": status}


def day28_metric(days, *, today) -> dict:
    """The D-010 reading of a set of Bahia days of use, read on the Bahia date `today`."""
    blocks = [day28_block(n, days, today=today) for n in BLOCKS]
    met = [b["number"] for b in blocks if b["status"] == "met"]
    possible = [b["number"] for b in blocks if b["status"] != "missed"]
    result = {"blocks": blocks, "extension": [], "tie_break": False}
    if len(met) >= 3:
        return result | {"reading": "success"}
    if len(possible) <= 1:
        return result | {"reading": "not_confirmed"}
    if len(possible) > 2 or len(met) < 2:
        return result | {"reading": "pending"}
    # 2 of 4. Blocks 3 and 4 met: one extra block is enough (tie-break, DECISIONS.md D-038).
    extension = [day28_block(n, days, today=today) for n in EXTENSION]
    needed = 1 if met == [3, 4] else 2
    extra_met = sum(b["status"] == "met" for b in extension)
    extra_possible = sum(b["status"] != "missed" for b in extension)
    if extra_met >= needed:
        reading = "success"
    elif extra_possible < needed:
        reading = "not_confirmed"
    else:
        reading = "extension"
    return result | {"extension": extension, "tie_break": needed == 1, "reading": reading}


def first_sign_in(owner):
    """The Bahia day a tester's window starts, or None before it (D-061).

    The access link lands on Início, which records `app_opened`, so the first event stands for the
    first sign-in. Django's own `last_login` keeps only the latest one.
    """
    first = SessionEvent.objects.filter(owner=owner).order_by("started_at").first()
    return first and timezone.localdate(first.started_at)  # Bahia day


def tester_metric(days, *, today, day_1) -> dict:
    """A tester's four blocks from their own day 1: 3 of 4 meets the bar, no extension (D-061)."""
    blocks = [day28_block(n, days, today=today, day_1=day_1) for n in BLOCKS]
    met = sum(b["status"] == "met" for b in blocks)
    possible = sum(b["status"] != "missed" for b in blocks)
    reading = "tester_met" if met >= 3 else "tester_missed" if possible < 3 else "pending"
    return {"blocks": blocks, "extension": [], "tie_break": False, "reading": reading}


# A return session opens after this many full days without one and offers at most this many
# reviews (spec 4.7).
RETURN_AFTER_DAYS = 3
RETURN_SESSION_REVIEWS = 5


def _day_of_return(studied, today) -> bool:
    """A day after 3 or more full days without study (spec 4.7), its return session over or not."""
    earlier = [day for day in studied if day < today]
    # Last session on Monday: Tuesday to Thursday are the full days, so Friday returns.
    return bool(earlier) and (today - max(earlier)).days - 1 >= RETURN_AFTER_DAYS


def in_return_session(owner, *, now=None) -> bool:
    """The first 5 reviews of a day after 3 or more full days without a session (4.7)."""
    today = day_of(owner, now)
    if not _day_of_return(session_days(owner), today):
        return False
    # Each card rated completes its own review event (D-025), so reviews end the return session
    # by count; any other activity completed today ends it at once (DECISIONS.md D-026).
    studied = SessionEvent.objects.filter(owner=owner).exclude(completed_at=None)
    studied = studied.exclude(kind=Kind.REVIEW_SESSION)
    start, end = day_range(owner, today)
    if studied.filter(completed_at__gte=start, completed_at__lt=end).exists():
        return False
    reviewed = owned(ReviewLog.objects.filter(reviewed_at__gte=start, reviewed_at__lt=end), owner)
    reviewed = reviewed.values("flashcard").distinct()
    return reviewed.count() < RETURN_SESSION_REVIEWS


def review_cap_today(owner, *, now=None):
    """The return session's cap while it has a review to offer, or None for the normal caps
    (DECISIONS.md D-026, D-082)."""
    return _return_cap(owner, now, in_return_session(owner, now=now))


def _return_cap(owner, now, returning):
    # With no review left, from the start or after the last one, a return session holds nothing
    # back: its questions and new cards would otherwise wait for an end that may never come.
    cap = RETURN_SESSION_REVIEWS
    return cap if returning and reviews_today_peek(owner, now=now, return_cap=cap) else None


def subtopic_station(subtopic, owner) -> dict:
    """Shared station metadata across reading, practice, cards and notebook."""
    blocks = list(Block.objects.filter(content__subtopic=subtopic))
    visible = [b for b in blocks if b.kind != "Flashcards"]
    questions = list(
        PracticeQuestion.objects.filter(subtopic=subtopic, archived=False).exclude(
            reference_answer=""
        )
    )
    answered = set(
        subtopic.attempts.filter(question__in=questions).values_list("question_id", flat=True)
    )
    has_passing = subtopic.attempts.filter(self_assessment__in=PASSING).exists()
    cards = Counter(
        subtopic.flashcards.filter(
            state__in=(Flashcard.State.PENDING, Flashcard.State.ACTIVE)
        ).values_list("state", flat=True)
    )
    siblings = [
        {
            "id": item.pk,
            "name": item.name,
            "order": item.order,
            "study_status": item.study_status,
        }
        for item in subtopic.concept.subtopics.order_by("order", "id")
    ]
    reason = completion_reason(subtopic)
    return {
        "area": subtopic.concept.area.name,
        "area_id": subtopic.concept.area_id,
        "concept_id": subtopic.concept_id,
        "study_status": subtopic.study_status,
        "review_needed": subtopic.review_needed,
        "completion_suggested": reason is not None,
        "completion_reason": reason,
        "check": knowledge_check(subtopic),
        "siblings": siblings,
        "progress": {
            "blocks_total": len(blocks),
            "blocks_read": sum(1 for b in blocks if b.read_at is not None),
            "sections_total": len(visible),
            "sections_read": sum(1 for b in visible if b.read_at is not None),
            "questions_total": len(questions),
            "questions_answered": len(answered),
            "has_passing_attempt": has_passing,
            "cards_pending": cards[Flashcard.State.PENDING],
            "cards_active": cards[Flashcard.State.ACTIVE],
        },
        "next_up": next_for_subtopic(subtopic, owner),
        # A completed subtopic leads with closing the session only on a day with study (D-069).
        "studied_today": studied_today(owner),
    }


def session_state(owner, *, now=None) -> dict:
    """Where today's guided session stands: what is left of the warm-up, then the focus step
    (D-066). It records no event and no offered queue."""
    returning = in_return_session(owner, now=now)
    return {
        "warmup": _warmup(owner, now, returning, record_offer=False),
        "resume": _focus_step(owner, returning),
        "studied_today": studied_today(owner, now=now),
    }


def studied_today(owner, *, now=None) -> bool:
    """Whether any activity was completed today; opening the app never completes one (D-069)."""
    start, end = day_range(owner, day_of(owner, now))
    completed = SessionEvent.objects.filter(completed_at__gte=start, completed_at__lt=end)
    return completed.filter(owner=owner).exists()


def session_closing(owner, *, now=None) -> dict:
    """What the closing screen shows (D-069, D-075, D-077). It writes nothing."""
    today = day_of(owner, now)
    start, end = day_range(owner, today)
    redo_day, recovered = redo_outlook(owner, now=now)
    days = {"reviews": next_review_day(owner, now=now), "questions": redo_day}
    return_day = min((day for day in days.values() if day), default=None)
    return {
        "return_day": return_day,
        "return_tomorrow": return_day == today + timedelta(days=1),
        "return_with": [kind for kind, day in days.items() if day and day == return_day],
        "recovered_today": recovered,
        "next": _focus_step(owner, in_return_session(owner, now=now)),
        "recalled_today": SessionRecall.objects.filter(
            owner=owner, created_at__gte=start, created_at__lt=end
        ).exists(),
    }


def _warmup(owner, now, returning, record_offer):
    # Início and Revisões record the day's offered queue; asking for the session does not (D-041).
    count = reviews_today if record_offer else reviews_today_peek
    cap = _return_cap(owner, now, returning)
    # While a return session has a review, only that: finishing anything else would end it
    # (D-026, D-067, D-082).
    missed, missed_next = (0, None) if cap else _missed(owner, now)
    return {
        "reviews": count(owner, now=now, return_cap=cap),
        "missed": missed,
        "missed_next": missed_next,
    }


def _missed(owner, now):
    """How many questions are left to redo today, within the cap, and where the next one is: the
    objective list first, `then` the first open question (D-067)."""
    objective, practice = missed_today(owner, now=now)
    following = None
    if practice:
        question = practice[0]
        following = {
            "kind": "question",
            "subtopic": question.subtopic_id,
            "question": question.pk,
        }
    if objective:
        # A screen that passes over the objective list can still lead to the open question.
        following = {"kind": "objective", "then": following}
    return len(objective) + len(practice), following


def _focus_step(owner, returning, next_steps=None):
    """The adaptive resume; in a return session, only the point where Diogo stopped (spec 4.7)."""
    if not returning:
        return _confirm_first(_smart_resume(owner, next_steps))
    last_stop = _last_stop(owner)
    return last_stop and {"action": "read", **last_stop}


def _confirm_first(resume):
    """A subtopic about to be started may already be known: its check passed in Prática, with no
    reading to resume, so the step is confirming it, not reading it (D-087)."""
    if resume and resume["action"] in ("start_track", "next"):
        reason = completion_reason(Subtopic.objects.get(pk=resume["subtopic"]))
        if reason:
            return {**resume, "action": "complete", "completion_reason": reason}
    return resume


def open_home(owner, *, now=None) -> dict:
    """Records `app_opened` (spec Q2) and returns what the home screen shows (spec 4.5.2)."""
    returning = in_return_session(owner, now=now)
    start_activity(Kind.APP_OPENED, owner=owner)
    steps = [] if returning else _next_steps(owner)
    warmup = _warmup(owner, now, returning, record_offer=True)
    return {
        "return_session": returning,
        "last_stop": _last_stop(owner),
        "warmup": warmup,
        "resume": _focus_step(owner, returning, steps),
        "next_steps": steps,
        "flagged_subtopics": [] if returning else _flagged_subtopics(owner),
        "reviews_today": warmup["reviews"],
        # With nothing to resume, tells a new account from one with something to read (D-063).
        "has_subtopics": owned(Subtopic.objects.all(), owner).exists(),
        "studied_today": studied_today(owner, now=now),
        # In a return session, only the stop and the reviews (spec 4.7).
        "plan_week": None if returning else plan_and_week(owner, now=now),
    }


def _last_reading(owner):
    return (
        SessionEvent.objects.filter(owner=owner, kind=Kind.READING)
        .select_related("subtopic__concept")
        .order_by("-started_at", "-id")
        .first()
    )


def _last_stop(owner):
    latest = _last_reading(owner)
    if latest is None:
        return None
    subtopic = latest.subtopic
    block = Block.objects.filter(
        content__subtopic=subtopic, order=resume_block_order(subtopic)
    ).first()
    return {
        "subtopic": subtopic.id,
        "subtopic_name": subtopic.name,
        "concept_name": subtopic.concept.name,
        # A preamble block has no heading (D-014); a re-import may have left no block at all.
        "block_heading": (block.heading or block.kind) if block else "",
    }


def _smart_resume(owner, next_steps=None):
    """Adaptive resume action so a completed subtopic never traps the home screen."""
    # The subtopic last read, as `last_stop`: opening another part elsewhere does not move it.
    latest = _last_reading(owner)
    subtopic = latest and latest.subtopic
    steps = next_steps if next_steps is not None else _next_steps(owner)
    if subtopic is None:
        first = next((s for s in steps if s["subtopic"]), None)
        if first:
            return {
                "action": "start_track",
                "subtopic": first["subtopic"],
                "subtopic_name": first["subtopic_name"],
                "concept_name": first["concept_name"],
                "track_name": first["track_name"],
            }
        return None

    blocks = list(Block.objects.filter(content__subtopic=subtopic))
    visible = [b for b in blocks if b.kind != "Flashcards"]
    sections_total = len(visible)
    sections_read = sum(1 for b in visible if b.read_at is not None)
    all_read = bool(blocks) and all(b.read_at is not None for b in blocks)
    pending_cards = subtopic.flashcards.filter(state=Flashcard.State.PENDING).count()

    if subtopic.study_status != Subtopic.StudyStatus.COMPLETED:
        # A passed check stands in for the reading, so there is none to go back to (D-087).
        reason = completion_reason(subtopic)
        if all_read or reason:
            return {
                "action": "complete" if reason else "practice",
                "completion_reason": reason,
                "subtopic": subtopic.pk,
                "subtopic_name": subtopic.name,
                "concept_name": subtopic.concept.name,
                "sections_read": sections_read,
                "sections_total": sections_total,
                "pending_cards": pending_cards,
            }
        order = resume_block_order(subtopic)
        block = next((b for b in blocks if b.order == order), None)
        return {
            "action": "read",
            "subtopic": subtopic.pk,
            "subtopic_name": subtopic.name,
            "concept_name": subtopic.concept.name,
            "block_heading": (block.heading or block.kind) if block else "",
            "sections_read": sections_read,
            "sections_total": sections_total,
            "pending_cards": pending_cards,
        }

    pending_notice = (
        {
            "subtopic": subtopic.pk,
            "subtopic_name": subtopic.name,
            "count": pending_cards,
        }
        if pending_cards > 0
        else None
    )
    nxt = next_for_subtopic(subtopic, owner)
    if nxt and nxt.get("subtopic"):
        return {
            "action": "next",
            "subtopic": nxt["subtopic"],
            "subtopic_name": nxt["subtopic_name"],
            "concept_name": nxt["concept_name"],
            "track_name": nxt.get("track_name", ""),
            "completed_subtopic": subtopic.name,
            "pending_notice": pending_notice,
        }
    if nxt and nxt["kind"] == "track_concept":
        return {
            "action": "prepare_concept",
            "track": nxt["track"],
            "track_name": nxt["track_name"],
            "concept_name": nxt["concept_name"],
            "area_name": nxt["area_name"],
            "completed_subtopic": subtopic.name,
            "pending_notice": pending_notice,
        }
    other_step = next((s for s in steps if s["subtopic"]), None)
    if other_step:
        return {
            "action": "next",
            "subtopic": other_step["subtopic"],
            "subtopic_name": other_step["subtopic_name"],
            "concept_name": other_step["concept_name"],
            "track_name": other_step["track_name"],
            "completed_subtopic": subtopic.name,
            "pending_notice": pending_notice,
        }
    # Off every track: the subtopic still to finish, the ones already started first.
    unfinished = (
        owned(Subtopic.objects.exclude(study_status=Subtopic.StudyStatus.COMPLETED), owner)
        .select_related("concept")
        .order_by("study_status", "concept__area__name", "concept__name", "order", "id")
        .first()
    )
    if unfinished:
        return {
            "action": "next",
            "subtopic": unfinished.pk,
            "subtopic_name": unfinished.name,
            "concept_name": unfinished.concept.name,
            "track_name": "",
            "completed_subtopic": subtopic.name,
            "pending_notice": pending_notice,
        }
    # Every subtopic is done, but a track's next concept has none written yet.
    tracks = Track.objects.filter(owner=owner).prefetch_related(
        "steps__concept__area", "steps__concept__subtopics"
    )
    for track in tracks.order_by("id"):
        if step := next_step(track):
            return {
                "action": "prepare_concept",
                "track": track.pk,
                "track_name": track.name,
                "concept_name": step.concept.name,
                "area_name": step.concept.area.name,
                "completed_subtopic": subtopic.name,
                "pending_notice": pending_notice,
            }
    if pending_cards > 0:
        return {
            "action": "cards",
            "subtopic": subtopic.pk,
            "subtopic_name": subtopic.name,
            "concept_name": subtopic.concept.name,
            "pending_cards": pending_cards,
        }
    return {
        "action": "all_done",
        "subtopic": subtopic.pk,
        "subtopic_name": subtopic.name,
        "concept_name": subtopic.concept.name,
        "completed_subtopic": subtopic.name,
    }


def _flagged_subtopics(owner):
    """Subtopics marked by the person with 'Marcado para revisar' (spec 3.2)."""
    rows = (
        owned(Subtopic.objects.filter(review_needed=True), owner)
        .select_related("concept")
        .order_by("concept__name", "order", "id")[:6]
    )
    return [
        {
            "id": row.pk,
            "name": row.name,
            "concept_name": row.concept.name,
            "study_status": row.study_status,
        }
        for row in rows
    ]


def _next_steps(owner):
    """Each track's next step, with the first subtopic of its concept still to finish."""
    steps = []
    for track in Track.objects.filter(owner=owner).prefetch_related("steps__concept__subtopics"):
        step = next_step(track)
        if step is None:
            continue
        subtopic = next(
            (
                s
                for s in step.concept.subtopics.all()
                if s.study_status != Subtopic.StudyStatus.COMPLETED
            ),
            None,
        )
        steps.append(
            {
                "track_name": track.name,
                "concept_name": step.concept.name,
                "subtopic": subtopic.id if subtopic else None,
                "subtopic_name": subtopic.name if subtopic else "",
            }
        )
    return steps


# Support metrics (spec 4.11.3) over the Bahia days `start` to `end`, both included. They inform
# the day 28 verdict and decide nothing (DECISIONS.md D-038, D-041).


def open_to_start(owner, *, start, end) -> dict:
    """Seconds from opening the app to starting an activity, the same Bahia day."""
    events = (
        SessionEvent.objects.filter(owner=owner)
        .annotate(day=TruncDate("started_at"))  # Bahia day
        .filter(day__range=(start, end))
        .order_by("started_at", "id")
    )
    opens, gaps, opened = 0, [], None
    for kind, day, started_at in events.values_list("kind", "day", "started_at"):
        if kind == Kind.APP_OPENED:
            opens, opened = opens + 1, (day, started_at)
        elif opened and opened[0] == day:
            gaps.append((started_at - opened[1]).total_seconds())
            opened = None
    return {"opens": opens, "started": len(gaps), "median_seconds": median(gaps) if gaps else None}


def reviews_done(owner, *, start, end) -> dict:
    """Distinct cards rated over the day's capped queue, never the backlog (D-011, D-041)."""
    # shortcut: queues are stored under the person's day and reviews read on the Bahia day, so a
    # review in the hours where the two days differ is counted against another day's queue, or
    # against none, and far from Bahia the fraction can read 0; read both alike when the
    # measurement changes day (D-083).
    queues = DailyReviewQueue.objects.filter(owner=owner, day__range=(start, end), offered__gt=0)
    offered = dict(queues.values_list("day", "offered"))
    rated = dict(
        owned(ReviewLog.objects.all(), owner)
        .annotate(day=TruncDate("reviewed_at"))  # Bahia day
        .filter(day__in=offered)
        .values("day")
        .annotate(cards=Count("flashcard", distinct=True))
        .values_list("day", "cards")
    )
    # A card rated outside the recorded queue cannot make a day more than done.
    days = [(day, min(rated.get(day, 0), cards), cards) for day, cards in sorted(offered.items())]
    total = sum(cards for _, _, cards in days)
    return {"days": days, "fraction": sum(done for _, done, _ in days) / total if total else None}


LATE_AFTER_DAYS = 14


def late_card_accuracy(owner, *, start, end) -> dict:
    """First rating of each card per Bahia day, more than 14 days after its concept's completion.

    A concept is completed when all its subtopics are, on the day of the last one (spec 4.4.6).
    Hard counts as recalled, as in Py-FSRS.
    """
    completed = {}
    for concept in Concept.objects.filter(area__owner=owner).prefetch_related("subtopics"):
        dates = [s.completed_at for s in concept.subtopics.all()]
        # Subtopics completed before D-041 have no date, so their concept cannot be placed.
        if dates and all(dates):
            completed[concept.id] = timezone.localdate(max(dates))  # Bahia day
    logs = (
        owned(ReviewLog.objects.all(), owner)
        .annotate(
            day=TruncDate("reviewed_at"),  # Bahia day
            concept=Coalesce("flashcard__concept", "flashcard__subtopic__concept"),
        )
        .filter(day__range=(start, end), concept__in=completed)
        # A same-day repeat comes right after the answer was shown, so it tests no recall.
        .order_by("flashcard_id", "day", "reviewed_at")
        .distinct("flashcard_id", "day")
        .values_list("concept", "day", "rating")
    )
    ratings = Counter(
        rating for concept, day, rating in logs if (day - completed[concept]).days > LATE_AFTER_DAYS
    )
    total = sum(ratings.values())
    recalled = ratings[ReviewLog.Rating.HARD] + ratings[ReviewLog.Rating.GOOD]
    return {
        "ratings": {rating: ratings[rating] for rating in ReviewLog.Rating.values},
        "accuracy": recalled / total if total else None,
    }


def plan_and_week(owner, *, now=None) -> dict:
    """The plan, the week and whether to invite the person to look at them again (spec 4.5.7 to
    4.5.9, DECISIONS.md D-084, D-085). It writes nothing."""
    settings = Settings.objects.filter(owner=owner).first() or Settings()
    today = day_of(owner, now)
    monday = today - timedelta(days=today.weekday())
    studied = {day for day in session_days(owner) if day <= today}
    done = sum(day >= monday for day in studied)
    # Today is not over, so it can still become a day of study.
    left = 7 - today.weekday() - (today in studied)
    goal = settings.weekly_goal_days
    plan = plan_text(settings)
    answered = settings.plan_answered_at
    invite = None
    if (
        studied
        and not _day_of_return(studied, today)
        and (answered is None or day_of(owner, answered) < monday)
    ):
        invite = "review" if plan or goal else "write"
    return {
        "plan": plan,
        # Out of reach, the goal is not named again until the next week: no state of failure.
        "goal": goal if goal and done + left >= goal else None,
        "week": {"done": done, "total": len(studied)} if goal and done else None,
        "invite": invite,
    }

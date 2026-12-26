"""The objective question bank (T7, DECISIONS.md D-050): the request Claude gets, what the blind
check keeps, and the "gabarito errado" report. The run itself is `services.run_generation`."""

import random
import re
from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Exists, Max, OuterRef, Q, Subquery
from django.db.models.functions import TruncDate
from django.utils import timezone
from organization.models import Area, Concept
from organization.owners import owned

from .ai import LETTERS
from .models import (
    Attempt,
    Content,
    MockExam,
    MockExamItem,
    ObjectiveAnswer,
    ObjectiveQuestion,
    PracticeQuestion,
    QuestionCollection,
    QuestionCollectionItem,
)

PER_RUN = 10
MIN_ANSWERS = 5  # below this, a percentage says more about luck than about the subject
COLLECTION_MAX = 200
MISSED_CAP = 5  # questions to redo a Bahia day, objective and open together (D-067)
WHOLE_BANK = "Todo o banco"
CONTEXT_MAX = 20000  # characters of a subtopic's text sent along
FORMATS = {
    ObjectiveQuestion.Format.CHOICES: "cinco alternativas (A a E), só uma correta",
    ObjectiveQuestion.Format.TRUE_FALSE: (
        "itens para julgar como Certo ou Errado: cada item é uma afirmação"
    ),
}
# "A) texto", "(b) texto", "C - texto": the screen adds the letters itself.
OPTION_LETTER = re.compile(r"^\(?[A-Ea-e][).:\-–]\s+")


def request_for(*, discipline, subject, board, format, subtopic=None):
    """What Claude is asked, and the job's params. From a subtopic, its concept is the subject
    and its text the context, so the questions cover what it teaches. Only a board, when the
    person gives one, makes it about an exam (D-063)."""
    context = ""
    if subtopic is not None:
        discipline, subject = subtopic.concept.area.name, subtopic.concept.name
        content = Content.objects.filter(subtopic=subtopic).first()
        context = content.raw_markdown[:CONTEXT_MAX] if content else ""
    lines = [
        f"Escreva {PER_RUN} questões objetivas inéditas.",
        f"Disciplina: {discipline}",
        f"Assunto: {subject}",
        *([f"Estilo da banca: {board}"] if board else []),
        f"Formato: {FORMATS[format]}.",
        "",
        "- No estilo da banca, nunca uma questão real de prova."
        if board
        else "- Nunca uma questão real de prova.",
        "- Cada questão tem uma única resposta correta, sem ambiguidade, que segue a fonte aberta.",
        "- Explicação curta: por que a resposta está certa"
        + (" e por que as outras estão erradas." if format == "choices" else "."),
        "- Base: a fonte e o ponto dela que sustentam o gabarito (a lei e o artigo, a obra e o "
        "capítulo, a página da documentação), com o endereço da página aberta.",
        "- Alternativas sem a letra na frente.",
        "- Varie a dificuldade (fácil, média, difícil) e os pontos do assunto.",
    ]
    if context:
        lines += ["", "Texto de estudo que as questões devem cobrir:", "~~~~", context, "~~~~"]
    params = {"discipline": discipline, "subject": subject, "board": board, "format": format}
    return "\n".join(lines), params


def save(job, result) -> str:
    """Files the run's questions under the discipline and subject typed; only those the blind
    check answered with the key go to the bank. Returns the line the screen shows."""
    params = job.params
    area = Area.objects.filter(owner=job.owner, name__iexact=params["discipline"]).first()
    area = area or Area.objects.create(owner=job.owner, name=params["discipline"])
    concept = Concept.objects.filter(area=area, name__iexact=params["subject"]).first()
    concept = concept or Concept.objects.create(area=area, name=params["subject"])
    checks = {c.get("numero"): c for c in result.checks}
    rows = []
    for number, q in enumerate(result.questions, 1):
        row = ObjectiveQuestion(
            concept=concept,
            generation=job,
            format=params["format"],
            statement=q.get("enunciado", "").strip(),
            options=[OPTION_LETTER.sub("", o.strip()) for o in q.get("alternativas", [])],
            key=q.get("gabarito", ""),
            explanation=q.get("explicacao", "").strip(),
            basis=q.get("base", "").strip(),
            board=params["board"],
            difficulty=q.get("dificuldade", ""),
            generated_by="claude",
        )
        check = checks.get(number, {})
        row.check_answer = check.get("resposta", "")[:1]
        row.check_note = check.get("motivo", "")
        problem = _malformed(row)
        if problem or row.check_answer != row.key:
            row.status = ObjectiveQuestion.Status.DISCARDED
            row.check_note = problem or row.check_note or "A checagem não respondeu esta questão."
        rows.append(row)
    ObjectiveQuestion.objects.bulk_create(rows)
    kept = sum(r.status == ObjectiveQuestion.Status.ACTIVE for r in rows)
    return f"{kept} de {len(rows)} questões passaram na checagem e foram para o banco."


def _malformed(row) -> str:
    if not (row.statement and row.explanation and row.basis):
        return "Faltou enunciado, explicação ou base."
    if row.key not in LETTERS[row.format]:
        return "Gabarito fora do formato."
    if row.difficulty not in ObjectiveQuestion.Difficulty.values:
        return "Dificuldade fora da lista."
    expected = 5 if row.format == ObjectiveQuestion.Format.CHOICES else 0
    if len(row.options) != expected or not all(row.options):
        return "Alternativas fora do formato."
    return ""


def report(question, note="") -> None:
    """ "Gabarito errado": out of the person's bank, kept for review (plan-testers 3.4)."""
    updated = ObjectiveQuestion.objects.filter(
        pk=question.pk, status=ObjectiveQuestion.Status.ACTIVE
    ).update(
        status=ObjectiveQuestion.Status.REPORTED,
        reported_at=timezone.now(),
        report_note=note.strip(),
    )
    if not updated:
        raise ValueError("Esta questão já saiu do banco.")


def bank(
    owner,
    *,
    discipline=None,
    subject=None,
    board="",
    difficulty="",
    question_format="",
    q="",
    collection=None,
    state="todas",
    now=None,
):
    """The person's questions in the bank that match the filters, oldest first. "Erradas" and
    "acertadas" follow the latest answer, so a question answered again can change lists.
    "Refazer" is today's capped list, longest waiting first; other filters narrow it (D-067)."""
    rows = owned(ObjectiveQuestion.objects.filter(status=ObjectiveQuestion.Status.ACTIVE), owner)
    if discipline:
        rows = rows.filter(concept__area_id=discipline)
    if subject:
        rows = rows.filter(concept_id=subject)
    if board:
        rows = rows.filter(board__iexact=board)
    if difficulty:
        rows = rows.filter(difficulty=difficulty)
    if question_format:
        rows = rows.filter(format=question_format)
    if collection:
        rows = rows.filter(collection_items__collection_id=collection)
    if q:
        # Case is ignored, accents are not: "acao" does not find "ação" (D-054).
        rows = rows.filter(statement__icontains=q)
    if state == "nao-respondidas":
        rows = rows.filter(answers__isnull=True)
    elif state in ("erradas", "acertadas"):
        latest = ObjectiveAnswer.objects.filter(question=OuterRef("pk")).order_by(
            "-answered_at", "-id"
        )
        rows = rows.annotate(last=Subquery(latest.values("correct")[:1])).filter(
            last=state == "acertadas"
        )
    elif state == "refazer":
        # Imported here because `activity.services` imports this module.
        from activity.services import in_return_session

        ids = [] if in_return_session(owner, now=now) else missed_today(owner, now=now)[0]
        # By id, never the sliced queryset, so the result can still be filtered and counted.
        rows = rows.filter(pk__in=ids).annotate(missed_at=Max("answers__answered_at"))
        rows = rows.order_by("missed_at", "id")
    return rows


def missed_today(owner, *, now=None) -> tuple[list[int], list[PracticeQuestion]]:
    """What is left to redo today: ids of objective questions, then open questions, each longest
    waiting first (D-067). Derived on every call, never stored. A return session has only its
    reviews, so callers check `in_return_session` first."""
    today = timezone.localdate(now)
    objective = _missed(
        owned(ObjectiveQuestion.objects.all(), owner),
        ObjectiveAnswer.objects.all(),
        "answered_at",
        miss=Q(correct=False) | Q(guessed=True),
        offered=Q(status=ObjectiveQuestion.Status.ACTIVE),
        today=today,
    )
    practice = _missed(
        owned(PracticeQuestion.objects.all(), owner),
        Attempt.objects.all(),
        "created_at",
        miss=Q(self_assessment=Attempt.SelfAssessment.WRONG),
        # The questions Prática shows.
        offered=Q(archived=False) & ~Q(reference_answer=""),
        today=today,
    )
    # The cap cuts the list the day began with; only then what was redone leaves it, slot and all.
    practice = practice[: MISSED_CAP - len(objective)]
    return [q.pk for q in objective if not q.redone], [q for q in practice if not q.redone]


def _missed(rows, answers, when, *, miss, offered, today):
    """The rows whose latest answer before `today` was a miss, longest waiting first and no more
    than the cap can use. One redone today is still here, even if it left the bank after."""
    answers = answers.filter(question=OuterRef("pk"))
    before = answers.filter(**{f"{when}__date__lt": today}).order_by(f"-{when}", "-id")
    return list(
        rows.annotate(
            redone=Exists(answers.filter(**{f"{when}__date__gte": today})),
            missed=Subquery(before.annotate(miss=miss).values("miss")[:1]),
            missed_at=Subquery(before.values(when)[:1]),
        )
        .filter(offered | Q(redone=True), missed=True)
        .order_by("missed_at", "id")[:MISSED_CAP]
    )


def facets(owner) -> dict:
    """The filter choices: only disciplines, subjects and boards that have questions."""
    rows = set(
        bank(owner).values_list(
            "concept__area_id", "concept__area__name", "concept_id", "concept__name", "board"
        )
    )
    areas = sorted({(r[0], r[1]) for r in rows}, key=lambda a: a[1].lower())
    concepts = sorted({(r[2], r[3], r[0]) for r in rows}, key=lambda c: c[1].lower())
    # The filter ignores case, so "Cebraspe" and "cebraspe" are one choice.
    boards = {r[4].lower(): r[4] for r in rows if r[4]}
    return {
        "disciplines": [{"id": i, "name": n} for i, n in areas],
        "subjects": [{"id": i, "name": n, "discipline": a} for i, n, a in concepts],
        "boards": sorted(boards.values(), key=str.lower),
    }


def score(flags) -> dict:
    """How many answers and the share that was right, with no percentage under MIN_ANSWERS."""
    answered = len(flags)
    accuracy = round(100 * sum(flags) / answered) if answered >= MIN_ANSWERS else None
    return {"answered": answered, "accuracy": accuracy}


def performance(owner, *, now=None) -> dict:
    """Answers and accuracy per discipline and subject over the last 7 and 30 Bahia days (D-055).

    One answer counts per question per day, the first: the key shows right after an answer, so a
    same-day retry tests the memory of it. Reported questions leave the count, since their key is
    in doubt. Sorted by name, never by accuracy, so nothing reads as a ranking.
    """
    today = timezone.localdate(now)
    week = today - timedelta(days=6)
    rows = (
        owned(
            ObjectiveAnswer.objects.filter(question__status=ObjectiveQuestion.Status.ACTIVE), owner
        )
        .annotate(day=TruncDate("answered_at"))
        .filter(day__range=(today - timedelta(days=29), today))
        .order_by("question_id", "day", "answered_at", "id")
        .distinct("question_id", "day")
        .values_list(
            "question__concept__area_id",
            "question__concept__area__name",
            "question__concept_id",
            "question__concept__name",
            "day",
            "correct",
        )
    )
    areas = {}
    for area_id, area_name, concept_id, concept_name, day, correct in rows:
        area = areas.setdefault(
            area_id, {"id": area_id, "name": area_name, "week": [], "month": [], "subjects": {}}
        )
        subject = area["subjects"].setdefault(
            concept_id, {"id": concept_id, "name": concept_name, "week": [], "month": []}
        )
        for node in (area, subject):
            node["month"].append(correct)
            if day >= week:
                node["week"].append(correct)

    def windows(node):
        return {
            "id": node["id"],
            "name": node["name"],
            "last_7": score(node["week"]),
            "last_30": score(node["month"]),
        }

    def by_name(node):
        return node["name"].lower()

    return {
        "min_answers": MIN_ANSWERS,
        "disciplines": [
            {
                **windows(area),
                "subjects": [windows(s) for s in sorted(area["subjects"].values(), key=by_name)],
            }
            for area in sorted(areas.values(), key=by_name)
        ],
    }


def save_collection(owner, *, name, **filters) -> QuestionCollection:
    """Freezes the questions the filters show now under a name (D-056)."""
    if owned(QuestionCollection.objects.filter(name__iexact=name), owner).exists():
        raise ValueError("Já existe um caderno com este nome.")
    ids = list(bank(owner, **filters).values_list("id", flat=True)[:COLLECTION_MAX])
    if not ids:
        raise ValueError("Nenhuma questão com estes filtros para guardar.")
    with transaction.atomic():
        collection = QuestionCollection.objects.create(owner=owner, name=name)
        QuestionCollectionItem.objects.bulk_create(
            QuestionCollectionItem(collection=collection, question_id=pk) for pk in ids
        )
    return collection


def collections(owner):
    """The person's cadernos with how many of their questions are still in the bank."""
    active = Q(items__question__status=ObjectiveQuestion.Status.ACTIVE)
    rows = owned(QuestionCollection.objects.all(), owner)
    return rows.annotate(size=Count("items", filter=active))


def start_exam(owner, *, size, collection=None, time_limit=None, now=None) -> MockExam:
    """Draws up to `size` questions at random from the bank or a caderno (D-056)."""
    rows = bank(owner, collection=collection.pk) if collection else bank(owner)
    ids = list(rows.values_list("id", flat=True))
    if not ids:
        raise ValueError("Não há questões no banco para um simulado.")
    now = now or timezone.now()
    with transaction.atomic():
        exam = MockExam.objects.create(
            owner=owner,
            source=collection.name if collection else WHOLE_BANK,
            time_limit=time_limit,
            started_at=now,
            ends_at=now + timedelta(minutes=time_limit) if time_limit else None,
        )
        MockExamItem.objects.bulk_create(
            MockExamItem(exam=exam, question_id=pk, position=n)
            for n, pk in enumerate(random.sample(ids, min(size, len(ids))), start=1)
        )
    return exam


def exam_result(items) -> dict:
    """Right answers over the questions that count, in all and per discipline. A blank counts
    as wrong; a question taken out of the bank before the end does not count."""
    counted = [i for i in items if i.answer_id or not i.choice]
    groups = {}
    for item in counted:
        area = item.question.concept.area
        groups.setdefault(area.id, {"name": area.name, "flags": []})["flags"].append(
            bool(item.answer_id) and item.answer.correct
        )

    def tally(flags):
        return {"correct": sum(flags), "total": len(flags)}

    return {
        **tally([f for g in groups.values() for f in g["flags"]]),
        "dropped": len(items) - len(counted),
        "disciplines": [
            {"name": g["name"], **tally(g["flags"])}
            for g in sorted(groups.values(), key=lambda g: g["name"].lower())
        ],
    }

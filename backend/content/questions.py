"""The objective question bank (T7, DECISIONS.md D-050): the request Claude gets, what the blind
check keeps, and the "gabarito errado" report. The run itself is `services.run_generation`."""

import re

from django.db.models import OuterRef, Subquery
from django.utils import timezone
from organization.models import Area, Concept
from organization.owners import owned

from .ai import LETTERS
from .models import Content, ObjectiveAnswer, ObjectiveQuestion

PER_RUN = 10
CONTEXT_MAX = 20000  # characters of a subtopic's text sent along
FORMATS = {
    ObjectiveQuestion.Format.CHOICES: "cinco alternativas (A a E), só uma correta",
    ObjectiveQuestion.Format.TRUE_FALSE: (
        "itens para julgar como Certo ou Errado, no estilo Cebraspe: cada item é uma afirmação"
    ),
}
# "A) texto", "(b) texto", "C - texto": the screen adds the letters itself.
OPTION_LETTER = re.compile(r"^\(?[A-Ea-e][).:\-–]\s+")


def request_for(*, discipline, subject, board, format, subtopic=None):
    """What Claude is asked, and the job's params. From a subtopic, its concept is the subject
    and its text the context, so the questions cover what it teaches."""
    context = ""
    if subtopic is not None:
        discipline, subject = subtopic.concept.area.name, subtopic.concept.name
        content = Content.objects.filter(subtopic=subtopic).first()
        context = content.raw_markdown[:CONTEXT_MAX] if content else ""
    lines = [
        f"Escreva {PER_RUN} questões objetivas inéditas de concurso público.",
        f"Disciplina: {discipline}",
        f"Assunto: {subject}",
        f"Estilo da banca: {board}",
        f"Formato: {FORMATS[format]}.",
        "",
        "- No estilo da banca, nunca uma questão real de prova.",
        "- Cada questão tem uma única resposta correta, sem ambiguidade, que segue a fonte aberta.",
        "- Explicação curta: por que a resposta está certa"
        + (" e por que as outras estão erradas." if format == "choices" else "."),
        "- Base: a lei e o artigo, ou a obra e o capítulo, que sustentam o gabarito, com o "
        "endereço da página aberta.",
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
    state="todas",
):
    """The person's questions in the bank that match the filters, oldest first. "Erradas" and
    "acertadas" follow the latest answer, so a question answered again can change lists."""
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
    return rows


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
    boards = {r[4].lower(): r[4] for r in rows}
    return {
        "disciplines": [{"id": i, "name": n} for i, n in areas],
        "subjects": [{"id": i, "name": n, "discipline": a} for i, n, a in concepts],
        "boards": sorted(boards.values(), key=str.lower),
    }

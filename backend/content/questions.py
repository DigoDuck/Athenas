"""The objective question bank (T7, DECISIONS.md D-050): the request Claude gets, what the blind
check keeps, and the "gabarito errado" report. The run itself is `services.run_generation`."""

import random
import re
from collections import Counter
from datetime import timedelta
from itertools import zip_longest

from django.db import IntegrityError, transaction
from django.db.models import Case, Count, Exists, F, Max, OuterRef, Q, Subquery, Value, When
from django.utils import timezone
from organization.days import day_in_sql, day_of
from organization.models import Area, Concept, Subtopic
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
MISSED_CAP = 5  # questions to redo a day, objective and open together (D-067, D-075)
LADDER = (1, 7, 21)  # days until a question on step 1, 2 or 3 returns; past them it is firm
RIGHT, PARTIAL, MISS = range(3)  # what a day's answers amount to: the worst of them (D-075)
FIRM_DAYS = 3  # right days that make an item firm, in D-076 and on the memory panel (D-086)
OBJECTIVE, OPEN = range(2)  # at the same step and return day, objective questions come first
WHOLE_BANK = "Todo o banco"
FRESH = timedelta(days=14)  # a key shown this recently proves little in a proof (D-088)
TAKEN = "Já existe um caderno com este nome."
CONTEXT_MAX = 20000  # characters of a subtopic's text sent along
FORMATS = {
    ObjectiveQuestion.Format.CHOICES: "cinco alternativas (A a E), só uma correta",
    ObjectiveQuestion.Format.TRUE_FALSE: (
        "itens para julgar como Certo ou Errado: cada item é uma afirmação"
    ),
}
# "A) texto", "(b) texto", "C - texto": the screen adds the letters itself.
OPTION_LETTER = re.compile(r"^\(?[A-Ea-e][).:\-–]\s+")

OPTION_NOTES = (
    "- Comentários: uma linha curta para cada alternativa, na ordem das alternativas, dizendo por "
    "que a errada está errada e por que a certa está certa, sem citar letras."
)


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
        "- Explicação curta: por que a resposta está certa.",
        *([OPTION_NOTES] if format == "choices" else []),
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
    area = area or Area.objects.get_or_create(owner=job.owner, name=params["discipline"])[0]
    concept = Concept.objects.filter(area=area, name__iexact=params["subject"]).first()
    concept = concept or Concept.objects.get_or_create(area=area, name=params["subject"])[0]
    checks = {c.get("numero"): c for c in result.checks}
    rows = []
    for number, q in enumerate(result.questions, 1):
        row = ObjectiveQuestion(
            concept=concept,
            generation=job,
            format=params["format"],
            statement=q.get("enunciado", "").strip(),
            options=[OPTION_LETTER.sub("", o.strip()) for o in q.get("alternativas", [])],
            option_notes=_option_notes(q, params["format"]),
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
            # Cut to their columns only now, so "Certo" is never read as a valid "C": one bad row
            # would take the whole paid batch with it.
            row.key, row.difficulty = row.key[:1], row.difficulty[:7]
        rows.append(row)
    ObjectiveQuestion.objects.bulk_create(rows)
    kept = sum(r.status == ObjectiveQuestion.Status.ACTIVE for r in rows)
    return f"{kept} de {len(rows)} questões passaram na checagem e foram para o banco."


def _option_notes(q, format) -> list[str]:
    """The five lines, or none: a line out of place would explain the wrong option (D-079)."""
    notes = q.get("comentarios")
    if format != ObjectiveQuestion.Format.CHOICES or not isinstance(notes, list):
        return []
    # PostgreSQL's JSON takes neither a NUL nor a lone surrogate, and one such line would cost the
    # whole run.
    notes = [
        n.strip() if isinstance(n, str) and not re.search("[\x00\ud800-\udfff]", n) else ""
        for n in notes
    ]
    return notes if len(notes) == 5 and all(notes) else []


def choice_note(question, choice) -> str:
    """The line on the option marked, when it is not the key. Only for after the answer."""
    if choice == question.key:
        return ""
    return dict(zip(LETTERS["choices"], question.option_notes, strict=False)).get(choice, "")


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
    "Refazer" is today's capped list in its own order; other filters narrow it (D-067, D-075)."""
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
        from activity.services import review_cap_today

        ids = [] if review_cap_today(owner, now=now) else missed_today(owner, now=now)[0]
        # By id, never the sliced queryset, so the result can still be filtered and counted.
        rows = rows.filter(pk__in=ids)
        rows = rows.order_by(Case(*[When(pk=pk, then=Value(n)) for n, pk in enumerate(ids)]))
    return rows


def missed_today(owner, *, now=None) -> tuple[list[int], list[PracticeQuestion]]:
    """What is left to redo today: ids of objective questions, then open questions, each in the
    order of the day's list (D-075). Derived on every call, never stored. A return session with a
    review left has only that, so callers check `review_cap_today` first (D-082)."""
    today = day_of(owner, now)
    waiting = []
    for key, (offered, days) in day_results(owner).items():
        # Only the days before today, so the list stays put while the person answers.
        step, due = _step(days, before=today)
        redone = days[-1][0] >= today
        if due and due <= today and (offered or redone):
            waiting.append((step, due, *key, redone))
    # The cap cuts the list the day began with; only then what was redone leaves it, slot and all.
    left = [row for row in sorted(waiting)[:MISSED_CAP] if not row[-1]]
    ids = [[pk for _, _, kind, pk, _ in left if kind == wanted] for wanted in (OBJECTIVE, OPEN)]
    practice = PracticeQuestion.objects.in_bulk(ids[1])
    return ids[0], [practice[pk] for pk in ids[1]]


def redo_outlook(owner, *, now=None) -> tuple:
    """For the closing: the next day, always after today, with a question to redo, or None (D-075);
    and how many questions, missed the last time on another day, came out right today (D-077)."""
    today = day_of(owner, now)
    tomorrow = today + timedelta(days=1)
    returns, recovered = [], 0
    for offered, days in day_results(owner).values():
        _, due = _step(days, before=tomorrow)
        if offered and due:
            # What the cap left out keeps its past return day and competes again tomorrow.
            returns.append(max(due, tomorrow))
        recovered += _step(days, before=today)[0] == 1 and (today, RIGHT) in days
    return min(returns, default=None), recovered


def redo_measures(owner, *, today) -> dict:
    """The plan's C2, read only (D-076): what became of each missed question, and on how many
    distinct days each question came out right. Per kind, over the questions still offered."""
    measures = {}
    rows = day_results(owner)
    for name, wanted in (("objective", OBJECTIVE), ("open", OPEN)):
        missed = {"recovered": 0, "not_yet": 0, "never_redone": 0}
        right_days = [0] * (FIRM_DAYS + 1)  # questions with 0, 1, 2 and 3 or more
        for (kind, _), (offered, days) in rows.items():
            days = [(day, result) for day, result in days if day <= today]
            if kind != wanted or not offered or not days:
                continue
            results = [result for _, result in days]
            right_days[min(results.count(RIGHT), FIRM_DAYS)] += 1
            if MISS in results:
                later = results[results.index(MISS) + 1 :]
                outcome = "recovered" if RIGHT in later else "not_yet" if later else "never_redone"
                missed[outcome] += 1
        measures[name] = {"missed": missed, "right_days": right_days}
    return measures


def firm_questions(owner) -> Counter:
    """How many questions still offered were right on FIRM_DAYS or more days, by area (D-086)."""
    firm = {OBJECTIVE: [], OPEN: []}
    for (kind, pk), (offered, days) in day_results(owner).items():
        if offered and [result for _, result in days].count(RIGHT) >= FIRM_DAYS:
            firm[kind].append(pk)
    objective = ObjectiveQuestion.objects.filter(pk__in=firm[OBJECTIVE])
    practice = PracticeQuestion.objects.filter(pk__in=firm[OPEN])
    areas = Counter(objective.values_list("concept__area", flat=True))
    areas.update(practice.values_list("subtopic__concept__area", flat=True))
    return areas


def day_results(owner) -> dict:
    """Every answered question, `{(kind, id): (offered now, [(day, result), ...])}`, days in
    order. One result per day, the worst: a repeat right after the key proves little (D-075)."""
    # shortcut: reads the person's whole history on each load, store each question's step and
    # return day when Início or the session gets slow.
    objective = ObjectiveAnswer.objects.annotate(
        day=day_in_sql(owner, "answered_at"),
        result=Case(When(Q(correct=False) | Q(guessed=True), then=MISS), default=RIGHT),
        offered=Q(question__status=ObjectiveQuestion.Status.ACTIVE),
    )
    # "Explicar com minhas palavras" has no question. Offered are the ones Prática shows.
    practice = Attempt.objects.exclude(question=None).annotate(
        day=day_in_sql(owner, "created_at"),
        result=Case(
            When(self_assessment=Attempt.SelfAssessment.WRONG, then=MISS),
            When(self_assessment=Attempt.SelfAssessment.PARTIAL, then=PARTIAL),
            default=RIGHT,
        ),
        offered=Q(question__archived=False) & ~Q(question__reference_answer=""),
    )
    results = {}
    for kind, answers in ((OBJECTIVE, objective), (OPEN, practice)):
        rows = owned(answers, owner).values_list("question_id", "offered", "day")
        for pk, offered, day, worst in rows.annotate(worst=Max("result")).order_by("day"):
            results.setdefault((kind, pk), (offered, []))[1].append((day, worst))
    return results


def _step(days, *, before) -> tuple:
    """The step the days before `before` leave a question on, 0 with none, and the day it returns,
    None when it does not (D-075)."""
    step, due = 0, None
    for day, result in days:
        if day >= before:
            break
        if result == MISS:
            step = 1
        elif result == PARTIAL:
            step = 2
        elif step == 0:
            step = len(LADDER)  # a first right answer earns one late return
        elif step > len(LADDER) or day < due:
            continue  # firm, or an early repeat, which proves little
        else:
            step += 1
        due = day + timedelta(days=LADDER[step - 1]) if step <= len(LADDER) else None
    return step, due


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
    """Answers and accuracy per discipline and subject over the last 7 and 30 days (D-055).

    One answer counts per question per day, the first: the key shows right after an answer, so a
    same-day retry tests the memory of it. Reported questions leave the count, since their key is
    in doubt. Sorted by name, never by accuracy, so nothing reads as a ranking.
    """
    today = day_of(owner, now)
    week = today - timedelta(days=6)
    rows = (
        owned(
            ObjectiveAnswer.objects.filter(question__status=ObjectiveQuestion.Status.ACTIVE), owner
        )
        .annotate(day=day_in_sql(owner, "answered_at"))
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
        raise ValueError(TAKEN)
    ids = list(bank(owner, **filters).values_list("id", flat=True)[:COLLECTION_MAX])
    if not ids:
        raise ValueError("Nenhuma questão com estes filtros para guardar.")
    try:
        with transaction.atomic():
            collection = QuestionCollection.objects.create(owner=owner, name=name)
            QuestionCollectionItem.objects.bulk_create(
                QuestionCollectionItem(collection=collection, question_id=pk) for pk in ids
            )
    except IntegrityError as error:  # a second click saved it since the check above
        raise ValueError(TAKEN) from error
    return collection


def collections(owner):
    """The person's cadernos with how many of their questions are still in the bank."""
    active = Q(items__question__status=ObjectiveQuestion.Status.ACTIVE)
    rows = owned(QuestionCollection.objects.all(), owner)
    return rows.annotate(size=Count("items", filter=active))


def key_shown(question, since, before=None, *, apart_from=None):
    """Whether the key of `question` was shown from `since` on: by an answer, or by a simulado
    that ended with it, which shows the key of a blank too. With `before`, up to that moment and
    leaving out the simulado `apart_from`, whose own answers are saved as it ends. Without it, a
    timed simulado not yet read counts by its limit: it ends then, whenever it is read (D-091)."""
    answers = ObjectiveAnswer.objects.filter(question=question, answered_at__gte=since)
    sittings = MockExamItem.objects.filter(question=question)
    if before is not None:
        answers = answers.filter(answered_at__lt=before).exclude(exam_item__exam=apart_from)
        sittings = sittings.filter(
            exam__finished_at__gte=since, exam__finished_at__lt=before
        ).exclude(exam=apart_from)
    else:
        sittings = sittings.filter(
            Q(exam__finished_at__gte=since) | Q(exam__finished_at=None, exam__ends_at__gte=since)
        )
    return Exists(answers) | Exists(sittings)


def start_exam(owner, *, size, collection=None, track=None, time_limit=None, now=None) -> MockExam:
    """Draws up to `size` questions at random from the bank or a caderno (D-056). From a theme, in
    turns between its assuntos, and first the questions that count in the theme's proof (D-088):
    the ones whose key was not shown lately, of the assuntos that have a subtopic."""
    now = now or timezone.now()
    rows = bank(owner, collection=collection.pk) if collection else bank(owner)
    if track:
        planned = ~Exists(Subtopic.objects.filter(concept=OuterRef("concept")))
        piles = {}
        for pk, concept, late in (
            rows.filter(concept__steps__track=track)
            .annotate(late=key_shown(OuterRef("pk"), now - FRESH) | planned)
            .values_list("id", "concept_id", "late")
        ):
            piles.setdefault((late, concept), []).append((random.random(), pk))

        def turns(wanted):
            chosen = [sorted(pile) for (late, _), pile in piles.items() if late == wanted]
            return [row[1] for turn in zip_longest(*chosen) for row in turn if row]

        ids = (turns(False) + turns(True))[:size]
    else:
        pool = list(rows.values_list("id", flat=True))
        ids = random.sample(pool, min(size, len(pool)))
    if not ids:
        raise ValueError("Não há questões no banco para um simulado.")
    with transaction.atomic():
        exam = MockExam.objects.create(
            owner=owner,
            source=(track or collection).name[:80] if track or collection else WHOLE_BANK,
            time_limit=time_limit,
            started_at=now,
            ends_at=now + timedelta(minutes=time_limit) if time_limit else None,
        )
        MockExamItem.objects.bulk_create(
            MockExamItem(exam=exam, question_id=pk, position=n) for n, pk in enumerate(ids, start=1)
        )
    return exam


# An item of a finished simulado that does not count: its question left the bank before the end,
# whether it was marked (so no answer was kept) or blank. `item_counts` is the same rule in Python.
DROPPED = Q(items__answer=None) & (
    ~Q(items__choice="") | Q(items__question__reported_at__lte=F("finished_at"))
)


def item_counts(item, finished_at) -> bool:
    if item.answer_id:
        return True
    reported_at = item.question.reported_at
    return not item.choice and (reported_at is None or reported_at > finished_at)


def exam_result(items, finished_at) -> dict:
    """Right answers over the questions that count, in all and per discipline. A blank counts
    as wrong; a question taken out of the bank before the end does not count."""
    counted = [i for i in items if item_counts(i, finished_at)]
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

"""Re-import of a parsed document into a subtopic. Identity follows the labels (spec 4.2.6)."""

import itertools
import json
import logging
import re
import threading
from collections import Counter, defaultdict
from datetime import UTC, timedelta
from pathlib import Path

import fsrs
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection, connections, transaction
from django.db.models import Min, Q, Value
from django.db.models.functions import Replace
from django.utils import timezone
from organization.days import day_of, day_range, day_start
from organization.models import Area, Concept, Settings, Step, Track
from organization.owners import owned
from organization.serializers import StepSerializer, SubtopicSerializer

from . import ai, images, questions
from .models import (
    Block,
    Content,
    DailyReviewQueue,
    Flashcard,
    Generation,
    Image,
    PracticeQuestion,
    ReviewLog,
)
from .parser import (
    CARD_LABEL_RE,
    FRONTMATTER_KEY_RE,
    QUESTION_RE,
    ParsedContent,
    Target,
    continued,
    contract_gaps,
    contract_heading,
    parse_markdown,
    reading_key,
    split_documents,
    with_origin,
)


@transaction.atomic
def import_content(subtopic, parsed: ParsedContent) -> None:
    if parsed.errors:
        raise ValueError("; ".join(parsed.errors))
    _save_content(subtopic, parsed)
    _sync_questions(subtopic, parsed)
    _sync_cards(subtopic, parsed)
    if parsed.level is not None:
        subtopic.level = parsed.level
        subtopic.save(update_fields=["level"])


def _save_content(subtopic, parsed):
    content, _ = Content.objects.update_or_create(
        subtopic=subtopic,
        defaults={
            "raw_markdown": parsed.raw,
            "state": parsed.state,
            "generated_by": parsed.generated_by,
        },
    )
    # A block with identical kind, heading and body keeps its read mark (DECISIONS.md D-015);
    # adding or moving an image line does not change the body it compares (D-033).
    read = defaultdict(list)
    for old in content.blocks.exclude(read_at=None):
        read[(old.kind, old.heading, reading_key(old.body))].append(old.read_at)
    content.blocks.all().delete()
    blocks = []
    for order, block in enumerate(parsed.blocks):
        marks = read[(block.kind, block.heading, reading_key(block.body))]
        blocks.append(
            Block(
                content=content,
                order=order,
                kind=block.kind,
                heading=block.heading,
                body=block.body,
                read_at=marks.pop() if marks else None,
            )
        )
    Block.objects.bulk_create(blocks)


def _sync_questions(subtopic, parsed):
    existing = {q.label: q for q in subtopic.questions.all()}
    for item in parsed.questions:
        values = {
            "prompt": item.prompt,
            "reference_answer": item.reference_answer or "",
            "hints": item.hints,
        }
        PracticeQuestion.objects.update_or_create(
            subtopic=subtopic, label=item.label, defaults={**values, "archived": False}
        )
    kept = {item.label for item in parsed.questions}
    for label, question in existing.items():
        if label not in kept and not question.archived:
            question.archived = True
            question.save(update_fields=["archived"])


def _sync_cards(subtopic, parsed):
    # Manual cards have no label and are not in the Markdown: a re-import never suspends them.
    cards = subtopic.flashcards.filter(origin=Flashcard.Origin.MARKDOWN)
    existing = {c.label: c for c in cards.select_for_update()}
    # Never the FSRS state or the due date: those belong to `_store_fsrs_state` (D-018).
    changed = ["front", "back", "state", "state_before_suspension", "reported_at", "report_note"]
    for item in parsed.cards:
        card = existing.get(item.label)
        if card is None:
            card = Flashcard.objects.create(
                subtopic=subtopic, label=item.label, front=item.front, back=item.back
            )
            start_fsrs_state(card)
            continue
        # A reported card stays out of review while its text is the one reported (D-048).
        reported = card.reported_at is not None and (card.front, card.back) == (
            item.front,
            item.back,
        )
        card.front, card.back = item.front, item.back
        if card.state == Flashcard.State.SUSPENDED and not reported:
            card.state = card.state_before_suspension or Flashcard.State.PENDING
            card.state_before_suspension = ""
            card.reported_at, card.report_note = None, ""
        card.save(update_fields=changed)
    kept = {item.label for item in parsed.cards}
    for label, card in existing.items():
        if label not in kept and card.state != Flashcard.State.SUSPENDED:
            # A rejected label that leaves and comes back starts over as pending (spec 4.3.4).
            rejected = card.state == Flashcard.State.REJECTED
            card.state_before_suspension = Flashcard.State.PENDING if rejected else card.state
            card.state = Flashcard.State.SUSPENDED
            card.save(update_fields=changed)


# "Novo tema" (DECISIONS.md D-040): one pasted AI answer becomes concepts and subtopics in a track.

NAME_MAX = 160  # Concept.name and Subtopic.name
FRONTMATTER_KEYS = {"area", "conceito", "subtema", "nivel", "origem"}
THEME_LOCK = 4045  # any constant: the advisory lock key for saving a round
KEPT = (
    "O subtema já tem outro texto, que fica como está. Para trocar, cole este documento no "
    "subtema, na Biblioteca."
)
NO_DOCUMENT = (
    "Nenhum documento encontrado. Cada subtema começa pelo frontmatter: uma linha ---, as linhas "
    "area, conceito e subtema, e outra linha ---. Copie a resposta pelo botão de copiar do bloco "
    "de código, não selecionando o texto."
)


@transaction.atomic
def import_theme(*, owner, area, track, origem, markdown, save=False) -> dict:
    """What the answer would create, and with `save` creates it, all or nothing.

    Area and track come from the screen; each document names its concept and subtopic. Names
    match what exists ignoring case, so a round never duplicates a row. Only what is missing is
    created: a subtopic that already has other text keeps it, like `scripts/theme.py push`
    without `--replace`, so nothing Diogo edited or studied changes here.
    """
    if save:
        # One round at a time: a second save of the same answer waits, then finds it done.
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [THEME_LOCK])
    documents, ignored, cut, ended = split_documents(markdown)
    area_obj = Area.objects.filter(owner=owner, name__iexact=area).first()
    track_obj = Track.objects.filter(owner=owner, name__iexact=track).first()
    report = {
        "area_new": area_obj is None,
        "track_new": track_obj is None,
        "complete": False,
        "documents": [],
        "warnings": [],
        "errors": [],
    }
    if not documents:
        # Chat AIs add bold, a period or a sentence around it: "Claro!\n\n**TRILHA COMPLETA**".
        # Never a heading: "## Trilha completa" titles a plan.
        report["complete"] = any(
            # Bold, a period, an emoji go; a colon, a question or a list marker make it a title.
            re.sub(r"[^\w\s:?|-]|_", "", line).strip().upper() == "TRILHA COMPLETA"
            for line in markdown.split("\n")
            if not re.match(r"\s*(#|[*+]\s)", line)
        )
        report["errors"].append(
            "A IA respondeu que a trilha está completa." if report["complete"] else NO_DOCUMENT
        )
        return report
    for stretch in ignored:
        # A contract heading, a card or a question (a continuation read as a wrapper leaves them
        # out), or a `---` with a `subtema` key, outside every document is content the split lost;
        # a chat line such as "**Subtema:** Volumes" is not.
        lines = stretch.split("\n")
        lost = (
            any(
                contract_heading(line.lstrip())
                or CARD_LABEL_RE.match(line)
                or QUESTION_RE.match(line)
                for line in lines
            )
            or _open_frontmatter(lines)
            or (
                any(line.strip() == "---" for line in lines)
                and any(
                    (k := FRONTMATTER_KEY_RE.match(line)) and k[1].lower() == "subtema"
                    for line in lines
                )
            )
        )
        report["errors" if lost else "warnings"].append(
            f"Um trecho com títulos ficou fora dos documentos: {_excerpt(stretch)}. Confira se a "
            "resposta veio inteira, no formato pedido; se for um exemplo na conversa em volta dos "
            "documentos, apague-o do texto colado."
            if lost
            else f"Texto fora dos documentos, ignorado: {_excerpt(stretch)}"
        )

    plans, seen = [], set()
    for text in documents:
        text = with_origin(text, origem)
        names = parse_markdown(text).frontmatter
        conceito, subtema = names.get("conceito", ""), names.get("subtema", "")
        parsed = parse_markdown(text, Target(area, conceito, subtema))
        errors = _document_errors(parsed, conceito, subtema)
        if (conceito.lower(), subtema.lower()) in seen:
            errors.append(f"Subtema repetido na resposta: {conceito} / {subtema}")
        seen.add((conceito.lower(), subtema.lower()))
        concept = area_obj and _named(area_obj.concepts, conceito)
        subtopic = concept and _named(concept.subtopics, subtema)
        stored = Content.objects.filter(subtopic=subtopic).first() if subtopic else None
        action = "create" if subtopic is None else "fill" if stored is None else "keep"
        warnings = parsed.warnings + contract_gaps(parsed)
        if action == "keep" or (stored and stored.raw_markdown == parsed.raw):
            # Never imported, so problems in its own text cannot block; a broken split still does.
            warnings = parsed.errors + warnings
        else:
            errors = parsed.errors + errors
        if stored and stored.raw_markdown == parsed.raw:
            action = "same"
        elif action == "keep":
            warnings.append(KEPT)
        joins_track = ""
        if concept and not concept.steps.filter(track=track_obj).exists():
            others = ", ".join(concept.steps.values_list("track__name", flat=True))
            joins_track = (
                f"O conceito {concept.name} já existe nesta área"
                + (f", na trilha {others}" if others else "")
                + ": os subtemas entram nele, e ele entra também nesta trilha."
            )
            warnings.append(joins_track)
        found = Image.objects.filter(owner=owner, name__in=parsed.images)
        found = set(found.values_list("name", flat=True))
        warnings += [f"Imagem não encontrada: {n}" for n in parsed.images if n not in found]
        plans.append((parsed, conceito, subtema, action))
        report["documents"].append(
            {
                "conceito": conceito,
                "subtema": subtema,
                "concept_new": concept is None,
                # An existing concept this round adds to the track, even with no new subtopic: the
                # note that says so, which is not a problem for the AI to fix.
                "joins_track": joins_track,
                "action": action,
                "state": parsed.state,
                "level": parsed.level,
                "generated_by": parsed.generated_by,
                "questions": len(parsed.questions),
                "cards": len(parsed.cards),
                "unsourced": sum(c.unsourced for c in parsed.callouts),
                "warnings": warnings,
                "errors": errors,
            }
        )
    # The chat's copy button drops the fences, so the request's last line is how a cut shows.
    if cut:
        report["documents"][-1]["warnings"].append(
            "O bloco de código da resposta não fechou: ela pode ter sido cortada. Confira o fim "
            "deste documento."
        )
    elif not ended:
        report["documents"][-1]["warnings"].append(
            "A resposta não termina com a linha <!-- fim --> do pedido: ela pode ter sido cortada. "
            "Confira o fim deste documento."
        )
    blocked = report["errors"] or any(d["errors"] for d in report["documents"])
    if not save or blocked:
        return report

    area_obj = area_obj or Area.objects.create(owner=owner, name=area)
    track_obj = track_obj or Track.objects.create(owner=owner, name=track)
    pending = 0
    for parsed, conceito, subtema, action in plans:
        concept = _named(area_obj.concepts, conceito)
        concept = concept or Concept.objects.create(area=area_obj, name=conceito)
        if not Step.objects.filter(track=track_obj, concept=concept).exists():
            _create(StepSerializer, owner, track=track_obj.pk, concept=concept.pk)
        if action in ("keep", "same"):
            continue
        subtopic = _named(concept.subtopics, subtema)
        subtopic = subtopic or _create(SubtopicSerializer, owner, concept=concept.pk, name=subtema)
        import_content(subtopic, parsed)
        pending += len(parsed.cards)
    report |= {"track": track_obj.pk, "pending": pending}
    return report


# A tag: lowercase name and attributes (`<script setup>`, `<li *ngFor="...">`), or `<!`, `</`.
TAG_RE = re.compile(
    r"<(?:[!?/].*|[a-z][a-z0-9-]*(?:\s+[a-z@:#.*(\[-][\w@:#.*()\[\]-]*"
    r"(?:=(?:\"[^\"]*\"|'[^']*'|[^\s\"'>]+))?)*\s*/?>)"
)


def _template(name):
    """The request's `<nome do subtema>`, or a real name the AI left inside its brackets."""
    if re.fullmatch(r"<\s*nome\b.*", name, re.IGNORECASE):
        return True
    return bool(re.fullmatch(r"<[^<>\s]*\s[^<>]*>", name)) and not TAG_RE.fullmatch(name)


def _document_errors(parsed, conceito, subtema):
    errors = []
    if not conceito or not subtema:
        errors.append("O frontmatter precisa de conceito e subtema")
    if len(conceito) > NAME_MAX or len(subtema) > NAME_MAX:
        errors.append(f"Nome de conceito ou subtema com mais de {NAME_MAX} caracteres")
    if any(_template(name) for name in (conceito, subtema)):
        errors.append(
            "Nome entre < e >: é o modelo do pedido, não um nome. Troque pelo nome real, ou "
            "apague o trecho se a IA só repetiu o modelo."
        )
    if not parsed.blocks:
        errors.append("Documento sem texto depois do frontmatter: a resposta foi cortada?")
    if _open_frontmatter(parsed.raw.split("\n")):
        errors.append("O documento termina num frontmatter que não fechou: a resposta foi cortada?")
    if continued(parsed.raw):
        errors.append(
            "Um bloco de código dentro do documento não fecha onde deveria: a resposta parece "
            "cortada e continuada num bloco novo, ou um bloco ficou sem fechar. Peça a resposta "
            "inteira de novo, ou corrija o texto colado."
        )
    kinds = [block.kind for block in parsed.blocks if block.kind != "extra"]
    for kind in (kind for kind, count in Counter(kinds).items() if count > 1):
        # Two documents run together when the second frontmatter was not recognized.
        errors.append(f"A seção {kind} aparece mais de uma vez: dois documentos se juntaram?")
    return errors


def _named(rows, name):
    # Ignoring case and the hyphens chat AIs write for "-", which the parser reads as one.
    plain = Replace(Replace("name", Value("\u2011"), Value("-")), Value("\u2010"), Value("-"))
    # A stored name in quotes (`"Had better"`, from tema.json) is the frontmatter's unquoted one.
    quoted = Q(plain__iexact=f'"{name}"') | Q(plain__iexact=f"'{name}'")
    rows = rows.annotate(plain=plain)
    return rows.filter(plain__iexact=name).first() or rows.filter(quoted).first()


def _open_frontmatter(lines):
    """Whether the lines end in the next document's frontmatter, cut before its closing `---`.

    Its keys follow the last rule: one is `subtema`, or all are frontmatter keys with `area` first
    as the request asks, the last one maybe cut in the middle of its name, even the first.
    """
    tail = list(itertools.takewhile(lambda ln: ln.strip() != "---", reversed(lines)))
    filled = [line for line in reversed(tail) if line.strip()]
    if len(tail) == len(lines) or not filled or not tail[-1].strip():
        return False  # no rule, nothing after it, or a title card set apart from it
    if fragment := re.fullmatch(r"\s*\**([\w-]+)", filled[-1]):
        if len(filled) == 1:
            return len(fragment[1]) > 1 and "area".startswith(fragment[1].lower())
        filled.pop()
    keys = [FRONTMATTER_KEY_RE.match(line) for line in filled]
    if not all(keys):
        return False
    names = [k[1].lower() for k in keys]
    return "subtema" in names or (names[0] == "area" and set(names) <= FRONTMATTER_KEYS)


def _create(serializer_class, owner, **data):
    # Reuses the serializers' append-at-the-end ordering, with its row lock.
    serializer = serializer_class(data=data, context={"owner": owner})
    serializer.is_valid(raise_exception=True)
    return serializer.save()


def _excerpt(text, size=80):
    line = " ".join(text.split())
    return f"«{line[:size]}…»" if len(line) > size else f"«{line}»"


# Pre-built courses (DECISIONS.md D-045, D-048): a catalog folder copied into one person's data.

IMAGE_CREDIT = ("generated_by", "source_url", "author", "license")


def catalog() -> dict[str, dict]:
    """Each course's `tema.json` by slug, its folder's name; the folder rides along as `folder`."""
    return {
        path.parent.name: json.loads(path.read_text(encoding="utf-8")) | {"folder": path.parent}
        for path in sorted(settings.CATALOG_DIR.glob("*/tema.json"))
    }


@transaction.atomic
def start_course(owner, slug) -> Track:
    """Copy course `slug` into `owner`'s data: only what is missing, never over their own text.

    The same rules as `import_theme`: names match ignoring case, and a subtopic that has text keeps
    it. Starting again after a new version adds what it has and the copy lacks. The cards enter
    active, since they passed the blind check and Diogo's reading in the course's PR (D-045).
    """
    course = catalog().get(slug)
    if course is None:
        raise LookupError(slug)
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [THEME_LOCK])
    folder = course["folder"]
    for image in course.get("images", []):
        name = Path(image["file"]).stem
        # A name the person already has is theirs: never replaced (scripts/theme.py push).
        if not Image.objects.filter(owner=owner, name=name).exists():
            credit = {key: image.get(key, "") for key in IMAGE_CREDIT}
            save_image(owner, name, (folder / image["file"]).read_bytes(), **credit)
    area = Area.objects.filter(owner=owner, name__iexact=course["area"]).first()
    area = area or Area.objects.create(owner=owner, name=course["area"])
    tracks = Track.objects.filter(owner=owner)
    # By slug first, so a renamed copy is updated, not duplicated.
    track = (
        tracks.filter(course=slug).first() or tracks.filter(name__iexact=course["track"]).first()
    )
    track = track or Track(owner=owner, name=course["track"])
    track.course, track.course_version = slug, course["version"]
    track.save()
    for item in course["concepts"]:
        concept = _named(area.concepts, item["name"]) or Concept.objects.create(
            area=area, name=item["name"], objective=item.get("objective", "")
        )
        if not Step.objects.filter(track=track, concept=concept).exists():
            _create(StepSerializer, owner, track=track.pk, concept=concept.pk)
        for entry in item["subtopics"]:
            subtopic = _named(concept.subtopics, entry["name"]) or _create(
                SubtopicSerializer, owner, concept=concept.pk, name=entry["name"]
            )
            if not entry.get("file") or Content.objects.filter(subtopic=subtopic).exists():
                continue
            text = (folder / entry["file"]).read_text(encoding="utf-8")
            import_content(
                subtopic, parse_markdown(text, Target(course["area"], item["name"], entry["name"]))
            )
            # Text-less until now, so its only Markdown cards are the ones just created.
            subtopic.flashcards.filter(state=Flashcard.State.PENDING).update(
                state=Flashcard.State.ACTIVE
            )
    return track


def save_image(owner, name, data, **credit) -> bool:
    """Store or replace the image called `name`; True when it is new (D-033)."""
    if not images.NAME_RE.fullmatch(name):
        raise ValueError(f"Nome de imagem inválido: {name}; use letras minúsculas, números e -")
    if found := images.problems(data, **credit):
        raise ValueError("; ".join(found))
    _, created = Image.objects.update_or_create(
        owner=owner,
        name=name,
        defaults={"data": data, "media_type": images.media_type(data), **credit},
    )
    return created


def _lock(card):
    """`card` as saved now, held until the transaction ends: two tabs never mix their writes."""
    fields = [f.attname for f in card._meta.concrete_fields if not f.is_relation]
    card.refresh_from_db(fields=fields, from_queryset=Flashcard.objects.select_for_update())


def approve_card(card) -> None:
    """Pending becomes active and new; the new card cap applies to it (spec 4.3.3)."""
    _decide(card, Flashcard.State.ACTIVE)


def reject_card(card) -> None:
    _decide(card, Flashcard.State.REJECTED)


@transaction.atomic
def create_manual_card(*, front, back, subtopic=None, concept=None) -> Flashcard:
    """On a subtopic or on a concept, never both; Diogo's own, so active (spec 4.3.5, Q6)."""
    if (subtopic is None) == (concept is None):
        raise ValueError("Escolha um subtema ou um conceito, não os dois.")
    card = Flashcard.objects.create(
        origin=Flashcard.Origin.MANUAL,
        subtopic=subtopic,
        concept=concept,
        front=front,
        back=back,
        state=Flashcard.State.ACTIVE,
    )
    start_fsrs_state(card)
    return card


@transaction.atomic
def update_manual_card(card, *, front, back) -> Flashcard:
    """Edit a manual card's text while keeping its review history and FSRS state (spec 3.3)."""
    _lock(card)
    if card.origin != Flashcard.Origin.MANUAL:
        raise ValueError("Cartões do Markdown são editados no conteúdo do subtema.")
    fields = ["front", "back"]
    # A reported card returns to review once its text changes, as a re-import does (D-048).
    if card.reported_at is not None and (front, back) != (card.front, card.back):
        card.state = card.state_before_suspension or Flashcard.State.ACTIVE
        card.state_before_suspension = ""
        card.reported_at, card.report_note = None, ""
        fields += ["state", "state_before_suspension", "reported_at", "report_note"]
    card.front, card.back = front, back
    card.save(update_fields=fields)
    return card


@transaction.atomic
def report_card(card, note="") -> None:
    """Reportar erro: out of its owner's review until its text changes (D-045, D-048)."""
    _lock(card)
    if card.state != Flashcard.State.ACTIVE:
        raise ValueError(f"O cartão {card} não está na revisão")
    card.state_before_suspension = card.state
    card.state = Flashcard.State.SUSPENDED
    card.reported_at, card.report_note = timezone.now(), note
    card.save(update_fields=["state", "state_before_suspension", "reported_at", "report_note"])


@transaction.atomic
def _decide(card, state):
    _lock(card)
    # One card at a time, and only a pending one: there is no "approve all" (spec 4.3.2).
    if card.state != Flashcard.State.PENDING:
        raise ValueError(f"O cartão {card.label} não está pendente")
    card.state = state
    card.save(update_fields=["state"])


# Review scheduling (spec 4.6, DECISIONS.md D-011, D-018, D-022 and D-078).

FSRS_RATINGS = {
    ReviewLog.Rating.AGAIN: fsrs.Rating.Again,
    ReviewLog.Rating.HARD: fsrs.Rating.Hard,
    ReviewLog.Rating.GOOD: fsrs.Rating.Good,
}


def start_fsrs_state(card) -> None:
    """Every card starts as a new Py-FSRS card keyed by its pk, whatever its approval state."""
    _store_fsrs_state(card, fsrs.Card(card_id=card.pk, due=_utc(None)))


@transaction.atomic
def rate_card(card, rating, *, now=None, review_duration=None, enable_fuzzing=True) -> ReviewLog:
    """Again, Hard or Good through Py-FSRS; there is no Easy (spec 4.6.2).

    `review_duration` is in whole milliseconds and never changes the schedule (D-070).
    """
    _lock(card)
    if card.state != Flashcard.State.ACTIVE:
        raise ValueError(f"O cartão {card} não está ativo")
    if rating not in ReviewLog.Rating.values:
        raise ValueError(f"Avaliação inválida: {rating}")
    rating = ReviewLog.Rating(rating)
    reviewed_at = _utc(now)
    fsrs_card, fsrs_log = _scheduler(card_owner(card), enable_fuzzing).review_card(
        fsrs.Card.from_dict(card.fsrs_card),
        FSRS_RATINGS[rating],
        review_datetime=reviewed_at,
        review_duration=review_duration,
    )
    _store_fsrs_state(card, fsrs_card)
    return ReviewLog.objects.create(
        flashcard=card, rating=rating, reviewed_at=reviewed_at, fsrs_log=fsrs_log.to_dict()
    )


def card_owner(card):
    return (card.subtopic.concept if card.subtopic_id else card.concept).area.owner


def review_queue(owner, *, now=None, return_cap=None) -> list[Flashcard]:
    """Today's cards: same-day repeats first, then new cards, then due cards.

    `return_cap` is the return session's cap (spec 4.7), or None on the day's normal rule.
    """
    repeats, picks = _today(owner, now, return_cap)
    return repeats + picks


def reviews_today(owner, *, now=None, return_cap=None) -> int:
    """The home screen's N: cards still to see today, never same-day repeats (D-022)."""
    return len(_today(owner, now, return_cap)[1])


def today_queue_peek(owner, *, now=None, return_cap=None) -> list[Flashcard]:
    """Read-only peek of today's queue for badges, without writing DailyReviewQueue (D-041)."""
    repeats, picks = _today(owner, now, return_cap, record_offer=False)
    return repeats + picks


def reviews_today_peek(owner, *, now=None, return_cap=None) -> int:
    """Read-only peek of today's remaining count for the navigation, without writing D-041's row."""
    return len(_today(owner, now, return_cap, record_offer=False)[1])


def next_review_day(owner, *, now=None):
    """The person's next day, always after today, whose queue has a card, or None (D-069)."""
    tomorrow = day_of(owner, now) + timedelta(days=1)
    active = owned(Flashcard.objects.filter(state=Flashcard.State.ACTIVE), owner)
    # Filtered, not `Settings.load`, which would create the row on a read.
    takes_new = not Settings.objects.filter(owner=owner, new_card_cap=0).exists()
    if takes_new and active.filter(reviews__isnull=True).exists():
        return tomorrow
    due = active.filter(reviews__isnull=False).aggregate(first=Min("due"))["first"]
    # A card the cap left out keeps its past date (D-011) and competes again tomorrow.
    return due and max(day_of(owner, due), tomorrow)


def _today(owner, now, return_cap, *, record_offer=True):
    now = _utc(now)
    today = day_of(owner, now)
    start, end = day_range(owner, today)
    settings = Settings.load(owner)
    active = owned(
        Flashcard.objects.filter(state=Flashcard.State.ACTIVE).select_related(
            "subtopic__concept__area", "subtopic__content", "concept__area"
        ),
        owner,
    )
    logs = owned(ReviewLog.objects.all(), owner)

    logs_today = logs.filter(reviewed_at__gte=start, reviewed_at__lt=end)
    seen_today = set(logs_today.values_list("flashcard_id", flat=True))
    introduced_today = (
        logs.values("flashcard_id")
        .annotate(first=Min("reviewed_at"))
        .filter(first__gte=start, first__lt=end)
        .count()
    )
    returning = return_cap is not None
    # The review cap counts distinct cards per day (Q14).
    review_cap = min(return_cap, settings.review_cap) if returning else settings.review_cap
    free = max(review_cap - len(seen_today), 0)

    due = active.filter(reviews__isnull=False, due__lt=end).exclude(id__in=seen_today).distinct()
    scheduler = _scheduler(owner)

    def priority(card):
        value = scheduler.get_card_retrievability(fsrs.Card.from_dict(card.fsrs_card), now)
        # The least likely to be recalled goes first; in a return session, the most likely (D-078).
        return (-value if returning else value, card.id)

    # Overflow stays due with its stored date untouched and competes again tomorrow (D-011).
    due = sorted(due, key=priority)[:free]
    # New cards take only what the due cards leave, and wait out a return session (D-078).
    new_left = 0 if returning else max(settings.new_card_cap - introduced_today, 0)
    new_slots = min(new_left, free - len(due))
    new = list(active.filter(reviews__isnull=True).order_by("id")[:new_slots])
    repeats = list(active.filter(id__in=seen_today, due__lte=now).order_by("due", "id"))
    if record_offer:
        _record_offer(owner, today, len(seen_today) + len(new) + len(due))
    return repeats, new + due


def _record_offer(owner, day, offered):
    # Rating a card only moves it from the picks to the seen set; approving cards or the end of
    # a return session grows the queue. So the day's queue is the largest one built that day.
    row, created = DailyReviewQueue.objects.get_or_create(
        owner=owner, day=day, defaults={"offered": offered}
    )
    if not created:
        DailyReviewQueue.objects.filter(pk=row.pk, offered__lt=offered).update(offered=offered)


def _scheduler(owner, enable_fuzzing=True):
    return fsrs.Scheduler(
        desired_retention=Settings.load(owner).desired_retention, enable_fuzzing=enable_fuzzing
    )


def _store_fsrs_state(card, fsrs_card):
    # The only writer of `fsrs_card` and `due`, so the two never drift apart (D-018).
    card.fsrs_card = fsrs_card.to_dict()
    card.due = fsrs_card.due
    card.save(update_fields=["fsrs_card", "due"])


def _utc(now):
    # Py-FSRS refuses datetimes that are not in UTC.
    return (now or timezone.now()).astimezone(UTC)


logger = logging.getLogger(__name__)
THEORY, QUESTIONS = Generation.Kind.THEORY, Generation.Kind.QUESTIONS
# A day's runs per person; a questions run asks for 10, so 50 a day (plan-courses 3.3).
GENERATIONS_PER_DAY = {THEORY: 3, QUESTIONS: 5}
# Past this, a running job's thread is gone (a redeploy or a restart): ai.DEADLINE plus a margin.
STALE = timedelta(minutes=20)
STOPPED = "A geração parou no meio, provavelmente porque o servidor reiniciou. Tente de novo."
SAVE_FAILED = "Erro inesperado ao guardar as questões. Tente de novo."
NO_GENERATIONS_LEFT = {
    THEORY: (
        f"As {GENERATIONS_PER_DAY[THEORY]} gerações de hoje já foram usadas. Amanhã tem mais; "
        "colar a resposta de outra IA continua valendo."
    ),
    QUESTIONS: (
        f"Os {GENERATIONS_PER_DAY[QUESTIONS]} lotes de questões de hoje já foram usados. Amanhã "
        "tem mais."
    ),
}


def generations_left(owner, kind=THEORY, *, now=None) -> int:
    """The runs left in the person's day. A run that failed before Claude wrote anything is free."""
    now = now or timezone.now()
    start = day_start(owner, day_of(owner, now))
    used = (
        Generation.objects.filter(owner=owner, kind=kind, created_at__gte=start)
        .exclude(status=Generation.Status.FAILED, output_tokens=0)
        .exclude(status=Generation.Status.RUNNING, created_at__lt=now - STALE)
        .count()
    )
    return max(0, GENERATIONS_PER_DAY[kind] - used)


def start_generation(owner, request, *, kind=THEORY, params=None) -> Generation:
    """Saves the job and, once it is committed, runs it in a thread of this process (D-049)."""
    with transaction.atomic():
        # One start at a time per person, so two clicks never pass the quota together.
        get_user_model().objects.select_for_update().get(pk=owner.pk)
        if generations_left(owner, kind) <= 0:
            raise ValueError(NO_GENERATIONS_LEFT[kind])
        job = Generation.objects.create(
            owner=owner, kind=kind, request=request, params=params or {}
        )
        transaction.on_commit(lambda: _spawn(job.pk))
    return job


def _spawn(pk):
    # shortcut: a thread of the web process, lost on a redeploy (then STALE marks it failed);
    # a worker service only if that happens in real use (docs/plan-courses.md 3.3).
    thread = threading.Thread(target=_run_in_thread, args=(pk,), daemon=True)
    thread.start()
    return thread


def _run_in_thread(pk):
    try:
        run_generation(pk)
    finally:
        # The thread's own database connection; Django only closes those of requests.
        connections.close_all()


def run_generation(pk) -> None:
    """Calls Claude for the job and writes the result once, at the end."""
    job = Generation.objects.get(pk=pk)
    if not connection.in_atomic_block:
        # Claude can take 15 minutes: a connection left idle that long may be cut by the host, and
        # the paid answer lost with it. The next query opens a new one.
        connection.close()
    try:
        if job.kind == QUESTIONS:
            result = ai.write_questions(job.request, job.params["format"])
        else:
            result = ai.generate(job.request)
        error = ""
    except ai.GenerationError as e:
        result, error = e.spent, str(e)
    except Exception:
        logger.exception("generation %s failed", pk)
        result, error = None, "Erro inesperado no servidor. Tente de novo."
    fields = {
        "status": Generation.Status.FAILED if error else Generation.Status.DONE,
        "error": error,
        "finished_at": timezone.now(),
    }
    if result:
        fields |= {
            "answer": result.text,
            "model": result.model,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "searches": result.searches,
            "cost_usd": result.cost_usd,
        }
    with transaction.atomic():
        # A job already marked stale stays failed, with nothing saved: the screen has moved on.
        running = Generation.objects.select_for_update().filter(
            pk=pk, status=Generation.Status.RUNNING
        )
        if running.first() is None:
            return
        if job.kind == QUESTIONS and not error:
            try:
                with transaction.atomic():
                    fields["answer"] = questions.save(job, result)
            except Exception:
                # Without this the row would stay running until STALE, with no reason given.
                logger.exception("generation %s: saving the questions failed", pk)
                fields |= {"status": Generation.Status.FAILED, "error": SAVE_FAILED}
        running.update(**fields)


def expire_generation(job, *, now=None) -> Generation:
    """Marks failed a job whose thread can no longer be running."""
    now = now or timezone.now()
    if job.status == Generation.Status.RUNNING and job.created_at < now - STALE:
        Generation.objects.filter(pk=job.pk, status=Generation.Status.RUNNING).update(
            status=Generation.Status.FAILED, error=STOPPED, finished_at=now
        )
        job.refresh_from_db()
    return job

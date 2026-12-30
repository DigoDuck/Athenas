"""Subtopic station metadata, code language segments, card context and manual card editing.

Written by the agent for the study experience upgrade (DECISIONS.md D-052);
`tests/acceptance/` stays Diogo's.
"""

import pytest
from activity.models import SessionEvent
from activity.services import complete_activity, record_attempt, start_activity
from content.models import Block, DailyReviewQueue, Flashcard
from content.parser import parse_markdown, split_segments
from content.services import create_manual_card, import_content, rate_card
from organization.models import Area, Concept, Step, Subtopic, Track
from organization.services import complete_subtopic

pytestmark = pytest.mark.django_db

DOC = """---
origem: claude
---

## Objetivo
Isolar o estado interno.

## Ideia central
O estado muda apenas por métodos públicos.

## Explicação
### Como funciona
Métodos validam invariantes.

```python
class Conta:
    def __init__(self):
        self._saldo = 0
```

## Prática
### P1: Por que esconder `_saldo`?
Resposta de referência: Para impedir estado inválido `conta._saldo = -10` [1].

## Resumo para o caderno
- Esconda atributos internos.

## Fontes
- [Python Docs](https://docs.python.org/3/tutorial/classes.html)

## Flashcards
- C1: O que o encapsulamento protege? :: As invariantes do estado interno.
"""


@pytest.fixture
def station_setup(owner):
    area = Area.objects.create(owner=owner, name="Programação")
    concept = Concept.objects.create(area=area, name="POO")
    first = Subtopic.objects.create(concept=concept, name="Encapsulamento", order=0)
    second = Subtopic.objects.create(concept=concept, name="Herança", order=1)
    later = Concept.objects.create(area=area, name="Arquitetura")
    later_sub = Subtopic.objects.create(concept=later, name="Camadas", order=0)
    track = Track.objects.create(owner=owner, name="Back-end")
    Step.objects.create(track=track, concept=concept, order=0)
    Step.objects.create(track=track, concept=later, order=1)
    import_content(first, parse_markdown(DOC))
    return {
        "area": area,
        "concept": concept,
        "first": first,
        "second": second,
        "later": later,
        "later_sub": later_sub,
        "track": track,
    }


def test_split_segments_preserves_fenced_code_language():
    segments = split_segments("Antes.\n```python\nx = 1\n```\n~~~\nsem linguagem\n~~~")

    assert [(s.kind, s.language, s.text) for s in segments] == [
        ("text", "", "Antes."),
        ("code", "python", "x = 1"),
        ("code", "", "sem linguagem"),
    ]


def test_station_endpoints_share_siblings_progress_next_up_and_hide_reference_in_reading(
    client, station_setup
):
    first = station_setup["first"]
    second = station_setup["second"]
    later_sub = station_setup["later_sub"]

    reading = client.get(f"/api/subtopics/{first.pk}/reading/").json()
    assert reading["area"] == "Programação"
    assert [s["name"] for s in reading["siblings"]] == ["Encapsulamento", "Herança"]
    assert reading["progress"]["cards_pending"] == 1
    assert reading["progress"]["questions_total"] == 1
    assert reading["progress"]["questions_answered"] == 0
    assert reading["next_up"] == {
        "kind": "subtopic",
        "subtopic": second.pk,
        "subtopic_name": "Herança",
        "concept_name": "POO",
        "completion_reason": None,
    }
    assert len(reading["questions"]) == 1
    assert "reference_answer" not in reading["questions"][0]

    # Once the sibling is completed, next_up advances across the track to the next concept.
    second.study_status = Subtopic.StudyStatus.COMPLETED
    second.save()
    practice = client.get(f"/api/subtopics/{first.pk}/practice/").json()
    assert practice["next_up"] == {
        "kind": "track_subtopic",
        "track": station_setup["track"].pk,
        "track_name": "Back-end",
        "concept_name": "Arquitetura",
        "subtopic": later_sub.pk,
        "subtopic_name": "Camadas",
        "completion_reason": None,
    }
    assert [b["kind"] for b in practice["mirror_blocks"]] == [
        "Ideia central",
        "Resumo para o caderno",
    ]
    assert practice["questions"][0]["reference_segments"][0]["kind"] == "text"


def test_editing_manual_card_keeps_review_history_and_markdown_card_cannot_be_patched(
    owner, client, station_setup
):
    first = station_setup["first"]
    manual = create_manual_card(subtopic=first, front="Frente 1", back="Verso 1")
    rate_card(manual, "good")
    due_before = manual.due
    fsrs_before = dict(manual.fsrs_card)

    blank = client.patch(
        f"/api/flashcards/{manual.pk}/", {"front": "   "}, content_type="application/json"
    )
    assert blank.status_code == 400

    updated = client.patch(
        f"/api/flashcards/{manual.pk}/",
        {"front": "Frente editada", "back": "Verso editado"},
        content_type="application/json",
    )
    assert updated.status_code == 200
    body = updated.json()
    assert (body["front"], body["back"]) == ("Frente editada", "Verso editado")
    assert (body["area_name"], body["concept_name"], body["subtopic_name"]) == (
        "Programação",
        "POO",
        "Encapsulamento",
    )
    manual.refresh_from_db()
    assert manual.reviews.count() == 1
    assert manual.due == due_before
    assert manual.fsrs_card == fsrs_before

    markdown_card = Flashcard.objects.get(subtopic=first, origin=Flashcard.Origin.MARKDOWN)
    refused = client.patch(
        f"/api/flashcards/{markdown_card.pk}/",
        {"front": "Tentativa"},
        content_type="application/json",
    )
    assert refused.status_code == 409


def test_subtopics_list_exposes_due_and_pending_flags_without_writing_daily_review_queue(
    owner, client, station_setup
):
    first = station_setup["first"]
    create_manual_card(subtopic=first, front="Pergunta", back="Resposta")

    rows = client.get("/api/subtopics/").json()
    first_row = next(r for r in rows if r["id"] == first.pk)
    second_row = next(r for r in rows if r["id"] == station_setup["second"].pk)

    assert first_row["has_cards_due"] is True
    assert first_row["pending_cards_count"] == 1
    assert second_row["has_cards_due"] is False
    assert second_row["pending_cards_count"] == 0
    assert not DailyReviewQueue.objects.filter(owner=owner).exists()


def test_completing_subtopic_returns_next_up_in_detail_payload(owner, client, station_setup):
    first = station_setup["first"]
    for blk in Block.objects.filter(content__subtopic=first):
        complete_activity(
            start_activity(
                SessionEvent.Kind.READING, owner=owner, subtopic=first, block_order=blk.order
            )
        )
    ev = start_activity(SessionEvent.Kind.EXPLANATION, owner=owner, subtopic=first)
    record_attempt(ev, text="Explicação", self_assessment="right")
    complete_subtopic(first)

    detail = client.get(f"/api/subtopics/{first.pk}/").json()
    assert detail["study_status"] == "completed"
    assert detail["next_up"]["subtopic"] == station_setup["second"].pk


def test_a_reported_manual_card_returns_once_its_text_changes(owner, client, station_setup):
    from content.services import report_card

    card = create_manual_card(subtopic=station_setup["first"], front="Frente", back="Verso")
    report_card(card, "verso errado")
    url = f"/api/flashcards/{card.pk}/"

    # The same text keeps it out of review, as a re-import does (D-048).
    client.patch(url, {"front": "Frente", "back": "Verso"}, content_type="application/json")
    card.refresh_from_db()
    assert card.state == Flashcard.State.SUSPENDED

    client.patch(url, {"back": "Verso corrigido"}, content_type="application/json")
    card.refresh_from_db()
    assert (card.state, card.back, card.reported_at, card.report_note) == (
        Flashcard.State.ACTIVE,
        "Verso corrigido",
        None,
        "",
    )


def test_editing_a_card_refuses_a_body_that_is_not_an_object(client, station_setup):
    card = create_manual_card(subtopic=station_setup["first"], front="Frente", back="Verso")

    response = client.patch(f"/api/flashcards/{card.pk}/", [1, 2], content_type="application/json")

    assert response.status_code == 400


def test_a_manual_card_never_carries_the_subtopics_generated_origin(client, station_setup):
    first = station_setup["first"]
    create_manual_card(subtopic=first, front="Minha pergunta", back="Minha resposta")

    cards = client.get(f"/api/flashcards/?subtopic={first.pk}").json()

    assert {(c["origin"], c["generated_by"]) for c in cards} == {
        ("markdown", "claude"),
        ("manual", ""),
    }

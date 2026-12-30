"""Hints in steps and the key ideas of a reference answer (DECISIONS.md D-080 and D-081).

Written by the agent; `tests/acceptance/` stays Diogo's.
"""

import json
from importlib import import_module

import pytest
from activity.models import SessionEvent
from activity.services import record_attempt, start_activity
from content.models import PracticeQuestion
from content.parser import (
    contract_gaps,
    parse_markdown,
    reference_ideas,
    without_reference_answers,
)
from content.services import import_content
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client
from organization.models import Area, Concept, Subtopic

FENCE = "```"
QUESTION = "### P1: Qual problema resolve?\n"
ANSWER = "Resposta de referência: O estado fica protegido.\n"


def doc(practice):
    return f"## Ideia central\nEsconder o estado interno.\n\n## Prática\n{practice}"


def question(practice):
    return parse_markdown(doc(practice)).questions[0]


def text_gaps(practice):
    gaps = contract_gaps(parse_markdown(doc(practice)))
    return [g for g in gaps if g.startswith(("Texto entre", "Dica:", "Pergunta"))]


@pytest.fixture
def subtopic(owner):
    area = Area.objects.create(owner=owner, name="Programação")
    concept = Concept.objects.create(area=area, name="Orientação a objetos")
    return Subtopic.objects.create(concept=concept, name="Encapsulamento")


@pytest.mark.parametrize(
    "line",
    [
        "Dica: Quem muda o estado?",
        "Dica 1: Quem muda o estado?",
        "**Dica:** Quem muda o estado?",
        "**Dica 2:** Quem muda o estado?",
        "**Dica 2**: Quem muda o estado?",
        "*Dica:* Quem muda o estado?",
        "**Dica: Quem muda o estado?**",
        "- Dica: Quem muda o estado?",
        "1. Dica: Quem muda o estado?",
        "- **Dica 1:** Quem muda o estado?",
        "> Dica: Quem muda o estado?",
        "💡 **Dica:** Quem muda o estado?",
    ],
)
def test_each_spelling_of_a_hint_line_is_read_without_its_label(line):
    practice = f"{QUESTION}{line}\n{ANSWER}"

    assert question(practice).hints == ["Quem muda o estado?"]
    assert question(practice).reference_answer == "O estado fica protegido."
    assert text_gaps(practice) == []


def test_hints_keep_the_document_order_and_a_blank_one_is_dropped():
    practice = f"{QUESTION}Dica 2: Primeira.\n\nDica:\n**Dica:**\nDica 1: `Segunda`.\n{ANSWER}"

    assert question(practice).hints == ["Primeira.", "`Segunda`."]
    assert question(QUESTION + ANSWER).hints == []
    assert text_gaps(QUESTION + ANSWER) == []


def test_a_mention_in_a_sentence_and_a_line_in_a_code_fence_are_not_hints():
    mention = "Lembre da dica: o acesso passa por um caminho.\n"
    code = f"{FENCE}yaml\nDica: valor\n{FENCE}\n"

    for text in (mention, code):
        practice = QUESTION + text + ANSWER
        assert question(practice).hints == []
        assert text_gaps(practice)[0].startswith("Texto entre ### P1 e a resposta")
        assert without_reference_answers(practice) == (QUESTION + text).strip()


def test_a_hint_after_the_reference_stays_in_the_answer_and_is_one_gap():
    practice = f"{QUESTION}{ANSWER}Dica: Tarde demais.\nDica: De novo.\n"

    found = question(practice)

    assert found.hints == []
    assert found.reference_answer.endswith("Dica: Tarde demais.\nDica: De novo.")
    [gap] = text_gaps(practice)
    assert gap.startswith("Dica: depois da resposta de referência em ### P1")
    assert without_reference_answers(practice) == QUESTION.strip()


def test_code_in_the_answer_and_a_hint_beside_the_label_raise_no_gap():
    fenced = f"{QUESTION}{ANSWER}{FENCE}yaml\nDica: valor\n{FENCE}\n"
    # The second line of the answer is what a hint read as the label's whole line would hide.
    beside = f"{QUESTION}Dica: Uma pista. Resposta de referência: O estado.\nE segue.\n"

    assert text_gaps(fenced) == []
    assert text_gaps(beside) == []


def test_another_text_line_beside_a_hint_is_still_a_gap():
    [gap] = text_gaps(f"{QUESTION}Dica: Uma pista.\nContinuação perdida.\n{ANSWER}")

    assert gap.startswith("Texto entre ### P1 e a resposta")


def test_the_reading_shows_the_prompts_without_hints_or_answers():
    practice = (
        f"Responda sem olhar.\n{QUESTION}Dica 1: Uma pista.\n{ANSWER}"
        "### P2: E agora?\n**Dica:** Outra. Resposta de referência: Depois.\n"
        "### P3: Sem resposta?\n- Dica: Mais uma.\n"
    )

    assert [q.hints for q in parse_markdown(doc(practice)).questions] == [
        ["Uma pista."],
        ["Outra."],
        ["Mais uma."],
    ]
    assert without_reference_answers(practice) == (
        f"Responda sem olhar.\n{QUESTION}### P2: E agora?\n### P3: Sem resposta?"
    )


def test_a_reimport_updates_the_hints_and_keeps_the_attempts(owner, subtopic):
    import_content(subtopic, parse_markdown(doc(f"{QUESTION}Dica: Antiga.\n{ANSWER}")))
    stored = PracticeQuestion.objects.get(subtopic=subtopic)
    event = start_activity(SessionEvent.Kind.QUESTION, owner=owner, question=stored)
    record_attempt(event, text="O estado.", self_assessment="partial")
    assert stored.hints == ["Antiga."]

    import_content(subtopic, parse_markdown(doc(f"{QUESTION}Dica: Nova.\nDica: Outra.\n{ANSWER}")))
    stored.refresh_from_db()
    assert stored.hints == ["Nova.", "Outra."]
    assert stored.attempts.count() == 1

    import_content(subtopic, parse_markdown(doc(QUESTION + ANSWER)))
    stored.refresh_from_db()
    assert stored.hints == []
    assert stored.attempts.count() == 1


def test_only_the_practice_of_the_owner_carries_hints_and_ideas(client, subtopic):
    practice = f"{QUESTION}Dica: Uma pista.\nResposta de referência:\n- Uma ideia.\n- Outra.\n"
    import_content(subtopic, parse_markdown(doc(practice)))
    url = f"/api/subtopics/{subtopic.pk}"

    [sent] = client.get(f"{url}/practice/").json()["questions"]
    preview = client.post(
        f"{url}/content/preview/", {"markdown": doc(practice)}, content_type="application/json"
    ).json()
    unseen = [client.get(f"{url}/{page}/").content.decode() for page in ("reading", "notebook")]

    assert (sent["hints"], sent["reference_ideas"]) == (["Uma pista."], ["Uma ideia.", "Outra."])
    assert preview["questions"][0]["hints"] == ["Uma pista."]
    assert not [page for page in unseen if "Uma pista" in page or "Uma ideia" in page]

    other = Client()
    other.force_login(get_user_model().objects.create_user("bruno"))
    assert other.get(f"{url}/practice/").status_code == 404


@pytest.mark.parametrize(
    "answer, ideas",
    [
        ("- Uma\n- Duas", ["Uma", "Duas"]),
        ("* Uma\n* Duas\n* Três\n* Quatro\n* Cinco", ["Uma", "Duas", "Três", "Quatro", "Cinco"]),
        ("1. Uma\n2. Duas", ["Uma", "Duas"]),
        ("- Uma ideia\n  em duas linhas\n- Duas", ["Uma ideia\nem duas linhas", "Duas"]),
        ("- Uma\n\n- Duas\n\n\n- Três", ["Uma", "Duas", "Três"]),
        ("- Uma\n  - detalhe\n- **Duas**", ["Uma\n- detalhe", "**Duas**"]),
        ("- Chame `sacar()`\n- Duas", ["Chame `sacar()`", "Duas"]),
    ],
)
def test_a_list_of_two_to_five_items_is_read_as_ideas(answer, ideas):
    assert reference_ideas(answer) == ideas


@pytest.mark.parametrize(
    "answer",
    [
        "",
        "- Uma",
        "- 1\n- 2\n- 3\n- 4\n- 5\n- 6",
        "Um parágrafo.\nEm duas linhas.",
        "As ideias são:\n- Uma\n- Duas",
        "- Uma\n- Duas\n\nE só.",
        f"{FENCE}\n- Uma\n- Duas\n{FENCE}",
        # The checklist shows plain text, so code, a picture or a callout in an item keeps the
        # screen that shows them whole.
        f"- Uma:\n  {FENCE}python\n  x = 1\n  {FENCE}\n- Duas",
        "- Uma:\n  ~~~\n  x = 1\n  ~~~\n- Duas",
        f"- {FENCE}python\n  x = 1\n  {FENCE}\n- Duas",
        "- Uma\n  ![Pilha](/api/images/pilha/)\n- Duas",
        "- Uma\n  > [!ia] Fonte: manual\n  > Um resumo.\n- Duas",
        "- Uma\n1. Outra lista",
        "- Uma\n- - -",
        "**Uma** e *duas*",
    ],
)
def test_any_other_shape_has_no_ideas(answer):
    assert reference_ideas(answer) == []


def test_the_shape_the_theme_request_asks_for_is_read_whole():
    # The example of `frontend/src/pages/themeRequest.js`: the list starts under the marker.
    found = question(
        f"{QUESTION}Dica: Uma.\nDica: Duas.\nResposta de referência:\n- Uma ideia.\n- Outra.\n"
    )

    assert found.hints == ["Uma.", "Duas."]
    assert reference_ideas(found.reference_answer) == ["Uma ideia.", "Outra."]


@pytest.mark.parametrize(
    "practice",
    [
        f"{QUESTION}- Dica: Uma.\n- Resposta de referência:\n  - Uma ideia.\n  - Outra.\n",
        f"{QUESTION}Resposta de referência:\n\n    - Uma ideia.\n    - Outra.\n",
        f"{QUESTION}> Resposta de referência:\n>   1. Uma ideia.\n>   2. Outra.\n",
    ],
)
def test_a_list_indented_under_its_label_is_read_as_ideas(practice):
    assert reference_ideas(question(practice).reference_answer) == ["Uma ideia.", "Outra."]


def test_an_answer_that_starts_on_the_line_of_its_label_keeps_its_indents():
    found = question(f"{QUESTION}Resposta de referência: Primeiro:\n  - um\n    - dois\n")

    assert found.reference_answer == "Primeiro:\n  - um\n    - dois"


@pytest.mark.django_db
def test_text_saved_before_hints_existed_gets_them_from_its_own_lines(subtopic):
    practice = f"{QUESTION}Dica: Uma pista.\n{ANSWER}### P2: E sem dica?\n{ANSWER}"
    import_content(subtopic, parse_markdown(doc(practice)))
    # Another person's P1: a label names a question only inside its subtopic.
    other = get_user_model().objects.create(username="outra-pessoa")
    concept = Concept.objects.create(area=Area.objects.create(owner=other, name="Inglês"), name="A")
    theirs = Subtopic.objects.create(concept=concept, name="Verbos")
    import_content(theirs, parse_markdown(doc(f"{QUESTION}Dica: Outra pista.\n{ANSWER}")))
    # Rows from before the column: the lines are in the stored texts and no hint is stored.
    PracticeQuestion.objects.update(hints=[])

    # The step the migration runs, taken from its operations, not the function alone.
    *_, step = import_module("content.migrations.0016_practicequestion_hints").Migration.operations
    step.code(apps, None)

    stored = PracticeQuestion.objects.order_by("subtopic_id", "label")
    assert list(stored.values_list("subtopic_id", "label", "hints")) == [
        (subtopic.pk, "P1", ["Uma pista."]),
        (subtopic.pk, "P2", []),
        (theirs.pk, "P1", ["Outra pista."]),
    ]


@pytest.mark.django_db(transaction=True)
def test_the_export_carries_the_hints_and_loads_back(subtopic, tmp_path, settings):
    settings.BACKUP_DIR = str(tmp_path)
    import_content(subtopic, parse_markdown(doc(f"{QUESTION}Dica: Uma pista.\n{ANSWER}")))
    call_command("backup")
    [export] = tmp_path.iterdir()
    rows = json.loads((export / "data.json").read_text(encoding="utf-8"))
    [row] = [r for r in rows if r["model"] == "content.practicequestion"]
    assert row["fields"]["hints"] == ["Uma pista."]

    call_command("flush", interactive=False)
    call_command("loaddata", str(export / "data.json"))

    assert PracticeQuestion.objects.get().hints == ["Uma pista."]

"""The objective question bank (slice T7, DECISIONS.md D-050). No test calls the Anthropic API:
`ai.write_questions` or the client is replaced in each one.

Written by the agent; `tests/acceptance/` stays Diogo's.
"""

import json
from datetime import datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import anthropic
import pytest
from activity.models import SessionEvent
from activity.services import session_days
from content import ai, questions, services
from content.models import Content, Generation, ObjectiveAnswer, ObjectiveQuestion
from django.contrib.auth import get_user_model
from django.utils import timezone
from organization.models import Area, Concept, Subtopic
from organization.owners import owner_export

ASK = {"discipline": "Direito Administrativo", "subject": "Atos administrativos"}
ASK |= {"board": "Cebraspe", "format": "choices"}


def question(key="B", **changes):
    return {
        "enunciado": "Quanto aos atributos do ato administrativo, assinale a opção correta.",
        "alternativas": ["A) Um", "B) Dois", "(c) Três", "Quatro", "Cinco"],
        "gabarito": key,
        "explicacao": "A presunção de legitimidade admite prova em contrário.",
        "base": "Lei 9.784/1999, art. 2º, https://www.planalto.gov.br/ccivil_03/leis/l9784.htm",
        "dificuldade": "media",
        **changes,
    }


def check(number, answer, why="Segue o texto da lei."):
    return {"numero": number, "resposta": answer, "motivo": why}


def written(questions, checks):
    return ai.Result(
        "",
        input_tokens=5000,
        output_tokens=9000,
        searches=3,
        cost_usd=Decimal("0.23"),
        questions=questions,
        checks=checks,
    )


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")


@pytest.fixture
def claude(monkeypatch):
    """`ai.write_questions` replaced by outcomes, one per run; `asked` keeps what it was sent."""
    outcomes, asked = [], []

    def write_questions(request, format):
        asked.append((request, format))
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(ai, "write_questions", write_questions)
    monkeypatch.setattr(services, "_spawn", services.run_generation)
    return SimpleNamespace(outcomes=outcomes, asked=asked)


def send(client, url, body):
    return client.post(url, body, content_type="application/json")


def generate(client, django_capture_on_commit_callbacks, body=ASK):
    with django_capture_on_commit_callbacks(execute=True):
        return send(client, "/api/objective-questions/generate/", body)


def bank(client, query=""):
    response = client.get(f"/api/objective-questions/?{query}")
    assert response.status_code == 200, response.json()
    return response.json()


def answer(client, question_id, choice, **extra):
    event = send(client, "/api/events/", {"kind": "objective"}).json()["id"]
    body = {"event": event, "question": question_id, "choice": choice, **extra}
    return send(client, "/api/objective-answers/", body)


def make(owner, concept=None, **fields):
    """A question already in the bank, as a finished run leaves it."""
    if concept is None:
        area = Area.objects.get_or_create(owner=owner, name="Português")[0]
        concept = Concept.objects.get_or_create(area=area, name="Crase")[0]
    values = {
        "format": "choices",
        "statement": "Assinale a frase correta.",
        "options": ["a", "b", "c", "d", "e"],
        "key": "A",
        "explanation": "Porque sim.",
        "basis": "Gramática, cap. 3",
        "board": "FGV",
        "difficulty": "facil",
        "generated_by": "claude",
    }
    return ObjectiveQuestion.objects.create(concept=concept, **values | fields)


def test_only_questions_the_blind_check_answers_with_the_key_reach_the_bank(
    client, owner, key, claude, django_capture_on_commit_callbacks
):
    Area.objects.create(owner=owner, name="direito administrativo")
    claude.outcomes.append(
        written(
            [question("B"), question("C"), question("D"), question("A", base="")],
            [check(1, "B"), check(2, "A", "A alternativa A também está certa."), check(4, "A")],
        )
    )

    response = generate(client, django_capture_on_commit_callbacks)

    assert response.status_code == 201
    job = client.get(f"/api/generations/{response.json()['id']}/").json()
    assert (job["kind"], job["status"]) == ("questions", "done")
    assert job["answer"] == "1 de 4 questões passaram na checagem e foram para o banco."
    saved = Generation.objects.get()
    assert (saved.output_tokens, saved.cost_usd) == (9000, Decimal("0.23"))
    # Filed under the discipline that already existed, whatever its case, and a new subject.
    assert list(Area.objects.values_list("name", flat=True)) == ["direito administrativo"]
    kept = ObjectiveQuestion.objects.get(status="active")
    assert kept.concept.name == "Atos administrativos"
    assert kept.options == ["Um", "Dois", "Três", "Quatro", "Cinco"]
    assert (kept.board, kept.generated_by, kept.generation, kept.key) == (
        "Cebraspe",
        "claude",
        saved,
        "B",
    )
    discarded = ObjectiveQuestion.objects.filter(status="discarded").order_by("id")
    assert [(q.key, q.check_answer, q.check_note) for q in discarded] == [
        ("C", "A", "A alternativa A também está certa."),
        ("D", "", "A checagem não respondeu esta questão."),
        ("A", "A", "Faltou enunciado, explicação ou base."),
    ]
    assert bank(client)["ids"] == [kept.id]
    request, format = claude.asked[0]
    assert format == "choices"
    for text in ("Direito Administrativo", "Atos administrativos", "Cebraspe", "A a E"):
        assert text in request


@pytest.mark.parametrize(
    "fmt, written_question, problem",
    [
        ("choices", question(alternativas=["a", "b", "c", "d"]), "Alternativas fora do formato."),
        ("choices", question(alternativas=["a", "b", "", "d", "e"]), "Alternativas fora do"),
        ("true_false", question("C"), "Alternativas fora do formato."),
        ("choices", question(dificuldade="extrema"), "Dificuldade fora da lista."),
        ("true_false", question("B", alternativas=[]), "Gabarito fora do formato."),
    ],
)
def test_a_malformed_question_is_discarded_even_when_the_check_agrees(
    client, key, claude, django_capture_on_commit_callbacks, fmt, written_question, problem
):
    claude.outcomes.append(written([written_question], [check(1, written_question["gabarito"])]))

    generate(client, django_capture_on_commit_callbacks, ASK | {"format": fmt})

    discarded = ObjectiveQuestion.objects.get()
    assert discarded.status == "discarded"
    assert discarded.check_note.startswith(problem)


def test_a_failed_run_saves_nothing_and_a_late_finish_never_fills_a_stale_job(
    client, key, claude, django_capture_on_commit_callbacks
):
    claude.outcomes.append(ai.GenerationError("A checagem das questões falhou.", written([], [])))

    generate(client, django_capture_on_commit_callbacks)

    job = Generation.objects.get()
    assert (job.status, job.output_tokens) == ("failed", 9000)
    assert "checagem" in job.error
    assert not ObjectiveQuestion.objects.exists() and not Concept.objects.exists()

    # Questions the bank cannot take fail the run with a reason instead of leaving it running.
    claude.outcomes.append(written([question(enunciado=None)], [check(1, "B")]))
    generate(client, django_capture_on_commit_callbacks)
    broken = Generation.objects.latest("id")
    assert (broken.status, broken.error) == ("failed", services.SAVE_FAILED)
    assert not ObjectiveQuestion.objects.exists()

    late = Generation.objects.create(
        owner=job.owner, kind="questions", request="x", params=ASK, status="failed"
    )
    claude.outcomes.append(written([question()], [check(1, "B")]))
    services.run_generation(late.pk)
    assert not ObjectiveQuestion.objects.exists()


def test_five_question_runs_a_day_counted_apart_from_theory(
    client, owner, key, claude, django_capture_on_commit_callbacks
):
    Generation.objects.create(owner=owner, request="tema", output_tokens=10)
    for _ in range(4):
        Generation.objects.create(owner=owner, kind="questions", request="x", output_tokens=10)
    free = Generation.objects.create(owner=owner, kind="questions", request="x", status="failed")
    assert free.output_tokens == 0
    claude.outcomes.append(written([], []))
    assert bank(client)["generation"]["left"] == 1

    assert generate(client, django_capture_on_commit_callbacks).status_code == 201
    over = generate(client, django_capture_on_commit_callbacks)

    assert over.status_code == 429
    assert "lotes de questões" in over.json()["detail"]
    assert client.get("/api/generations/").json()["left"] == 2


def test_the_request_is_checked_and_needs_the_key(client, monkeypatch, owner):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert bank(client)["generation"] == {
        "enabled": False,
        "left": 5,
        "limit": 5,
        "per_run": 10,
        "running": None,
    }
    assert send(client, "/api/objective-questions/generate/", ASK).status_code == 503
    no_subject = ASK | {"subject": ""}
    response = send(client, "/api/objective-questions/generate/", no_subject)
    assert response.status_code == 400
    other = get_user_model().objects.create_user("bruno")
    area = Area.objects.create(owner=other, name="Dele")
    theirs = Subtopic.objects.create(concept=Concept.objects.create(area=area, name="X"), name="Y")
    response = send(client, "/api/objective-questions/generate/", ASK | {"subtopic": theirs.pk})
    assert response.status_code == 400
    assert not Generation.objects.exists()


def test_from_a_subtopic_its_text_is_the_context_and_its_concept_the_subject(
    client, owner, key, claude, django_capture_on_commit_callbacks
):
    area = Area.objects.create(owner=owner, name="Direito Constitucional")
    concept = Concept.objects.create(area=area, name="Direitos fundamentais")
    subtopic = Subtopic.objects.create(concept=concept, name="Remédios constitucionais")
    Content.objects.create(subtopic=subtopic, raw_markdown="## Ideia central\nO habeas corpus.")
    claude.outcomes.append(written([question()], [check(1, "B")]))
    body = {"board": "FGV", "format": "choices", "subtopic": subtopic.pk}

    generate(client, django_capture_on_commit_callbacks, body)

    request, _ = claude.asked[0]
    assert "Direitos fundamentais" in request and "O habeas corpus." in request
    assert ObjectiveQuestion.objects.get().concept == concept
    assert Concept.objects.count() == 1


@pytest.mark.parametrize(
    "fmt, written_question",
    [("choices", question("B")), ("true_false", question("C", alternativas=[]))],
)
def test_without_a_board_nothing_claude_is_told_assumes_an_exam_and_the_bank_lists_none(
    client, owner, key, claude, django_capture_on_commit_callbacks, fmt, written_question
):
    claude.outcomes.append(written([written_question], [check(1, written_question["gabarito"])]))
    body = {"discipline": "Biologia", "subject": "Fotossíntese", "format": fmt}

    response = generate(client, django_capture_on_commit_callbacks, body)

    assert response.status_code == 201, response.json()
    request, _ = claude.asked[0]
    assert "Biologia" in request and "Fotossíntese" in request
    told = f"{ai.QUESTIONS_SYSTEM} {ai.CHECK_SYSTEM} {request}".lower()
    for word in ("banca", "concurso", "candidato", "cebraspe"):
        assert word not in told
    everything = bank(client)
    shown = client.get(f"/api/objective-questions/{everything['ids'][0]}/").json()
    assert (shown["board"], everything["boards"]) == ("", [])


def test_the_bank_never_shows_a_key_before_the_answer_and_filters_by_what_was_typed(client, owner):
    first = make(owner, difficulty="dificil")
    area = Area.objects.create(owner=owner, name="Informática")
    second = make(owner, Concept.objects.create(area=area, name="Redes"), board="cebraspe")
    third = make(owner, format="true_false", options=[], key="E", statement="A CRASE 100% ocorre.")
    make(owner, status="discarded")
    make(owner, status="reported")

    everything = bank(client)
    shown = client.get(f"/api/objective-questions/{first.id}/").json()

    assert everything["ids"] == [first.id, second.id, third.id]
    assert everything["disciplines"] == [
        {"id": area.id, "name": "Informática"},
        {"id": first.concept.area_id, "name": "Português"},
    ]
    assert [s["name"] for s in everything["subjects"]] == ["Crase", "Redes"]
    assert everything["boards"] == ["cebraspe", "FGV"]
    assert not {"key", "explanation", "basis"} & set(shown)
    assert (shown["discipline"], shown["subject"], shown["generated_by"]) == (
        "Português",
        "Crase",
        "claude",
    )
    assert bank(client, f"discipline={area.id}")["ids"] == [second.id]
    assert bank(client, f"subject={first.concept_id}")["ids"] == [first.id, third.id]
    assert bank(client, "board=CEBRASPE")["ids"] == [second.id]
    assert bank(client, "difficulty=dificil")["ids"] == [first.id]
    assert bank(client, "question_format=true_false")["ids"] == [third.id]
    assert bank(client, "q=%20crase%20")["ids"] == [third.id]
    assert bank(client, "q=100%25")["ids"] == [third.id]
    assert bank(client, "q=%20%20")["ids"] == everything["ids"]
    assert client.get("/api/objective-questions/?difficulty=extrema").status_code == 400
    assert client.get(f"/api/objective-questions/?q={'a' * 101}").status_code == 400


def test_answering_reveals_the_key_records_history_and_counts_as_a_day_of_use(client, owner):
    q = make(owner, key="C")

    wrong = answer(client, q.id, "A")
    right = answer(client, q.id, "C")

    assert wrong.status_code == right.status_code == 201
    assert (wrong.json()["correct"], wrong.json()["key"]) == (False, "C")
    assert (wrong.json()["explanation"], wrong.json()["basis"]) == (q.explanation, q.basis)
    assert right.json()["correct"] is True
    assert list(q.answers.values_list("choice", "correct")) == [("A", False), ("C", True)]
    events = SessionEvent.objects.filter(kind="objective")
    assert events.count() == 2 and not events.filter(completed_at=None).exists()
    assert timezone.localdate() in session_days(owner)


def test_only_the_request_for_a_to_e_asks_for_a_line_per_option():
    typed = {"discipline": "Biologia", "subject": "Fotossíntese", "board": ""}

    choices, _ = questions.request_for(**typed, format="choices")
    judged, _ = questions.request_for(**typed, format="true_false")

    assert "uma linha curta para cada alternativa, na ordem das alternativas" in choices
    assert "sem citar letras" in choices
    assert "Comentários" not in judged and "linha curta" not in judged


NOTES = ["Nota um.", "Nota dois.", "Nota três.", "Nota quatro.", "Nota cinco."]


@pytest.mark.parametrize(
    "fmt, changes, kept",
    [
        ("choices", {"comentarios": [f"  {n}\n" for n in NOTES]}, NOTES),
        ("choices", {"comentarios": NOTES[:4]}, []),
        ("choices", {"comentarios": [*NOTES, "Nota seis."]}, []),
        ("choices", {"comentarios": [*NOTES[:4], "  "]}, []),
        ("choices", {"comentarios": [*NOTES[:4], None]}, []),
        ("choices", {"comentarios": [*NOTES[:4], "Nota\x00cinco."]}, []),
        ("choices", {"comentarios": [*NOTES[:4], "Nota\ud800cinco."]}, []),
        ("choices", {"comentarios": [*NOTES[:4], "Nota\udc00cinco."]}, []),
        ("choices", {"comentarios": None}, []),
        ("choices", {}, []),
        ("true_false", {"alternativas": [], "gabarito": "C", "comentarios": NOTES}, []),
    ],
)
def test_five_whole_lines_are_kept_and_bad_ones_never_cost_the_question(
    client, key, claude, django_capture_on_commit_callbacks, fmt, changes, kept
):
    asked = question(**changes)
    claude.outcomes.append(written([asked], [check(1, asked["gabarito"])]))

    generate(client, django_capture_on_commit_callbacks, ASK | {"format": fmt})

    saved = ObjectiveQuestion.objects.get()
    assert (saved.status, saved.option_notes) == ("active", kept)


def test_the_line_on_a_wrong_choice_comes_only_with_its_answer(client, owner):
    q = make(owner, key="C", option_notes=NOTES)
    before = make(owner, key="C")
    judged = make(owner, format="true_false", options=[], key="E")

    shown = client.get(f"/api/objective-questions/{q.id}/").json()
    assert not {"option_notes", "choice_note"} & set(shown)
    assert "Nota" not in json.dumps([shown, bank(client)])

    wrong = answer(client, q.id, "B").json()
    assert wrong["choice_note"] == "Nota dois."
    # The other lines stay behind.
    assert "option_notes" not in wrong and "Nota três." not in json.dumps(wrong)
    assert answer(client, q.id, "C").json()["choice_note"] == ""
    assert answer(client, before.id, "B").json()["choice_note"] == ""
    assert answer(client, judged.id, "C").json()["choice_note"] == ""


def test_an_answer_needs_a_letter_of_its_format_and_ends_one_event_once(client, owner):
    q = make(owner, format="true_false", options=[], key="E")
    event = send(client, "/api/events/", {"kind": "objective"}).json()["id"]
    reading = send(client, "/api/events/", {"kind": "review_session"}).json()["id"]

    def body(choice, event=event):
        return {"event": event, "question": q.id, "choice": choice}

    assert send(client, "/api/objective-answers/", body("A")).status_code == 400
    assert send(client, "/api/objective-answers/", body("E", reading)).status_code == 409
    assert send(client, "/api/objective-answers/", body("E")).status_code == 201
    assert send(client, "/api/objective-answers/", body("C")).status_code == 409
    assert list(q.answers.values_list("choice", flat=True)) == ["E"]


def test_a_guess_is_saved_with_its_answer_and_changes_no_number(client, owner):
    q, missed = make(owner), make(owner)

    unmarked = answer(client, q.id, "A")
    right = answer(client, q.id, "A", guessed=True)
    wrong = answer(client, missed.id, "B", guessed=True)

    assert [r.status_code for r in (unmarked, right, wrong)] == [201, 201, 201]
    returned = [(r.json()["correct"], r.json()["guessed"]) for r in (unmarked, right, wrong)]
    assert returned == [(True, False), (True, True), (False, True)]
    assert list(q.answers.values_list("correct", "guessed")) == [(True, False), (True, True)]
    # A right guess is still a right answer in the bank's filters and in Desempenho (D-055).
    assert bank(client, "state=acertadas")["ids"] == [q.id]
    assert bank(client, "state=erradas")["ids"] == [missed.id]
    assert questions.performance(owner)["disciplines"][0]["last_7"]["answered"] == 2
    exported = [json.dumps(row) for row in json.loads(owner_export(owner))]
    assert sum('"guessed": true' in row for row in exported) == 2

    assert answer(client, q.id, "A", guessed="talvez").status_code == 400
    assert q.answers.count() == 2


def test_not_answered_wrong_and_right_follow_the_latest_answer(client, owner):
    untouched, missed, fixed = make(owner), make(owner), make(owner)
    answer(client, missed.id, "B")
    answer(client, fixed.id, "B")
    answer(client, fixed.id, "A")

    assert bank(client, "state=nao-respondidas")["ids"] == [untouched.id]
    assert bank(client, "state=erradas")["ids"] == [missed.id]
    assert bank(client, "state=acertadas")["ids"] == [fixed.id]


def test_gabarito_errado_takes_the_question_out_of_the_bank_and_keeps_it(client, owner):
    q = make(owner)
    answer(client, q.id, "A")

    reported = send(client, f"/api/objective-questions/{q.id}/report/", {"note": "É a letra B."})

    assert reported.status_code == 204
    q.refresh_from_db()
    assert (q.status, q.report_note) == ("reported", "É a letra B.")
    assert q.reported_at is not None and q.answers.count() == 1
    assert bank(client)["ids"] == []
    assert client.get(f"/api/objective-questions/{q.id}/").status_code == 404
    assert answer(client, q.id, "B").status_code == 409
    assert send(client, f"/api/objective-questions/{q.id}/report/", {}).status_code == 409


def test_another_persons_questions_are_not_found_and_not_answerable(client, owner):
    bruno = get_user_model().objects.create_user("bruno")
    area = Area.objects.create(owner=bruno, name="Dele")
    theirs = make(bruno, Concept.objects.create(area=area, name="Dele"))
    job = Generation.objects.create(owner=bruno, kind="questions", request="x")

    assert bank(client)["ids"] == [] and bank(client)["disciplines"] == []
    assert bank(client)["generation"]["running"] is None
    assert client.get(f"/api/objective-questions/{theirs.id}/").status_code == 404
    assert send(client, f"/api/objective-questions/{theirs.id}/report/", {}).status_code == 404
    assert answer(client, theirs.id, "A").status_code == 400
    assert answer(client, theirs.id, "A", guessed=True).status_code == 400
    assert client.get(f"/api/generations/{job.id}/").status_code == 404
    assert not theirs.answers.exists()


def test_the_bank_and_its_answers_go_into_the_persons_export(client, owner):
    q = make(owner)
    answer(client, q.id, "A")
    other = get_user_model().objects.create_user("bruno")
    make(other, Concept.objects.create(area=Area.objects.create(owner=other, name="B"), name="B"))

    models = [row["model"] for row in json.loads(owner_export(owner))]

    assert models.count("content.objectivequestion") == 1
    assert models.count("content.objectiveanswer") == 1


def test_the_screen_finds_a_running_job_again_until_it_goes_stale(client, owner):
    job = Generation.objects.create(owner=owner, kind="questions", request="x")
    assert bank(client)["generation"]["running"] == job.id

    Generation.objects.filter(pk=job.pk).update(created_at=timezone.now() - timedelta(minutes=21))

    assert bank(client)["generation"]["running"] is None
    job.refresh_from_db()
    assert job.status == "failed"


# The two calls, against a fake Anthropic client.


def message(*content, stop_reason="end_turn", model="claude-opus-5-5"):
    return SimpleNamespace(
        content=list(content),
        stop_reason=stop_reason,
        model=model,
        container=None,
        usage=SimpleNamespace(
            input_tokens=1000,
            cache_creation_input_tokens=0,
            cache_read_input_tokens=0,
            output_tokens=2000,
            server_tool_use=SimpleNamespace(web_search_requests=1),
        ),
    )


def block(type, text="", **fields):
    return SimpleNamespace(type=type, text=text, **fields)


def tool_call(questions):
    return block("tool_use", name="registrar_questoes", input={"questoes": questions})


class FakeStream:
    def __init__(self, outcome):
        self.outcome = outcome

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def __iter__(self):
        return iter(())

    def get_final_message(self):
        return self.outcome


@pytest.fixture
def api(monkeypatch):
    sent, outcomes = [], []

    def stream(**kwargs):
        sent.append(kwargs)
        return FakeStream(outcomes.pop(0))

    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(stream=stream)))
    monkeypatch.setattr(anthropic, "Anthropic", lambda **kwargs: client)
    return sent, outcomes


def test_the_check_never_sees_the_key_and_both_calls_are_billed(api):
    sent, outcomes = api
    secret = question("D", explicacao="SEGREDO", base="FONTE SECRETA", comentarios=NOTES)
    outcomes.append(
        message(
            block("server_tool_use"),
            tool_call([{"enunciado": "rascunho"}]),
            block("fallback"),
            tool_call([secret]),
            stop_reason="tool_use",
            model="claude-opus-4-8",
        )
    )
    outcomes.append(message(block("text", json.dumps({"respostas": [check(1, "D")]}))))

    result = ai.write_questions("pedido", "choices")

    assert result.questions == [secret]
    assert result.checks == [check(1, "D")]
    tool = sent[0]["tools"][-1]
    assert (tool["name"], tool["strict"]) == ("registrar_questoes", True)
    assert "comentarios" in tool["input_schema"]["properties"]["questoes"]["items"]["required"]
    asked = sent[1]["messages"][0]["content"]
    assert secret["enunciado"] in asked and "E) Cinco" in asked
    assert "SEGREDO" not in asked and "FONTE SECRETA" not in asked and "gabarito" not in asked
    assert "Nota" not in asked and "comentarios" not in asked
    # One pass with no searches: caching it would only add the price of writing the cache.
    assert "tools" not in sent[1] and "cache_control" not in sent[1]
    assert sent[1]["output_config"]["format"]["type"] == "json_schema"
    assert sent[1]["output_config"]["effort"] == "high"
    # 1,000 and 2,000 tokens at the fallback's price, then at Opus 5.5's, and a search each.
    assert result.cost_usd == Decimal("0.065") + Decimal("0.054")


def test_certo_ou_errado_has_no_lines_to_hand_over(api):
    sent, outcomes = api
    outcomes.append(message(tool_call([question("C", alternativas=[])]), stop_reason="tool_use"))
    outcomes.append(message(block("text", json.dumps({"respostas": [check(1, "C")]}))))

    ai.write_questions("pedido", "true_false")

    fields = sent[0]["tools"][-1]["input_schema"]["properties"]["questoes"]["items"]["properties"]
    assert "comentarios" not in fields and "explicacao" in fields


def test_no_questions_or_an_unreadable_check_fail_with_what_was_spent(api):
    _, outcomes = api
    # The declined model's call goes with its partial answer; the fallback wrote only text.
    declined = tool_call([question("C", alternativas=[])])
    outcomes.append(message(declined, block("fallback"), block("text", "Não consegui.")))
    with pytest.raises(ai.GenerationError, match="sem entregar") as missing:
        ai.write_questions("pedido", "true_false")
    assert missing.value.spent.output_tokens == 2000

    outcomes.append(message(tool_call([question("C", alternativas=[])]), stop_reason="tool_use"))
    outcomes.append(message(block("text", "não é json")))
    with pytest.raises(ai.GenerationError, match="checagem") as unreadable:
        ai.write_questions("pedido", "true_false")
    assert unreadable.value.spent.output_tokens == 4000

    outcomes.append(message(stop_reason="refusal"))
    with pytest.raises(ai.GenerationError, match="questões sobre este assunto"):
        ai.write_questions("pedido", "choices")


BAHIA = ZoneInfo("America/Bahia")
NOW = datetime(2026, 12, 16, 10, 0, tzinfo=BAHIA)


def answered(q, when, correct=True):
    """An answer already in history; the event is not what these tests are about."""
    return ObjectiveAnswer.objects.create(
        question=q, choice="A" if correct else "B", correct=correct, answered_at=when
    )


def only_subject(owner):
    (discipline,) = questions.performance(owner, now=NOW)["disciplines"]
    (subject,) = discipline["subjects"]
    return subject


def test_performance_counts_bahia_days_over_7_and_30_days(owner):
    for when in (
        datetime(2026, 12, 9, 23, 30, tzinfo=BAHIA),  # 02:30 UTC on the 10th, still the 9th here
        datetime(2026, 12, 10, 0, 30, tzinfo=BAHIA),
        datetime(2026, 11, 17, 0, 30, tzinfo=BAHIA),
        datetime(2026, 11, 16, 23, 30, tzinfo=BAHIA),
        datetime(2026, 12, 17, 0, 30, tzinfo=BAHIA),  # after NOW: never counted
    ):
        answered(make(owner), when)

    subject = only_subject(owner)

    assert subject["last_7"] == {"answered": 1, "accuracy": None}
    assert subject["last_30"] == {"answered": 3, "accuracy": None}


def test_performance_counts_the_first_answer_of_each_question_per_day(owner):
    q = make(owner)
    answered(q, NOW - timedelta(hours=1), correct=False)
    answered(q, NOW - timedelta(minutes=55))  # right after seeing the key
    answered(q, NOW - timedelta(days=2))

    subject = only_subject(owner)

    assert subject["last_7"]["answered"] == 2
    for i in range(3):
        answered(make(owner), NOW - timedelta(days=i))
    assert only_subject(owner)["last_7"] == {"answered": 5, "accuracy": 80}


def test_performance_shows_a_percentage_from_5_answers_and_sorts_by_name(owner):
    area = Area.objects.create(owner=owner, name="Informática")
    redes, bancos = (Concept.objects.create(area=area, name=n) for n in ("redes", "Bancos"))
    for i in range(4):
        answered(make(owner, redes), NOW - timedelta(hours=i))
    for i in range(5):
        answered(make(owner, bancos), NOW - timedelta(hours=i), correct=i == 0)
    answered(make(owner), NOW)

    disciplines = questions.performance(owner, now=NOW)["disciplines"]

    assert [d["name"] for d in disciplines] == ["Informática", "Português"]
    informatica = disciplines[0]
    assert [s["name"] for s in informatica["subjects"]] == ["Bancos", "redes"]
    assert informatica["subjects"][0]["last_7"] == {"answered": 5, "accuracy": 20}
    assert informatica["subjects"][1]["last_7"] == {"answered": 4, "accuracy": None}
    assert informatica["last_30"] == {"answered": 9, "accuracy": 56}


def test_a_reported_question_leaves_performance_and_keeps_its_answer(client, owner):
    q = make(owner)
    answer(client, q.id, "A")
    assert client.get("/api/objective-questions/performance/").json()["disciplines"] != []

    send(client, f"/api/objective-questions/{q.id}/report/", {"note": "Gabarito duvidoso."})

    performance = client.get("/api/objective-questions/performance/").json()
    assert performance == {"min_answers": 5, "disciplines": []}
    assert q.answers.count() == 1


def test_performance_never_shows_another_persons_answers(client, owner):
    bruno = get_user_model().objects.create_user("bruno")
    area = Area.objects.create(owner=bruno, name="Dele")
    theirs = make(bruno, Concept.objects.create(area=area, name="Dele"))
    answered(theirs, timezone.now())

    response = client.get("/api/objective-questions/performance/")

    assert response.status_code == 200
    assert response.json()["disciplines"] == []

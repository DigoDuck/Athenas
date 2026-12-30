"""Findings of the outside code review of 2026-12-30 that were real (DECISIONS.md D-091): what it
costs to lose a write, a paid run or a count. Each test failed before its fix.

Written by the agent; `tests/acceptance/` stays Diogo's.
"""

import json
from datetime import timedelta
from types import SimpleNamespace

import pytest
from activity.models import SessionEvent
from activity.services import (
    choose_in_exam,
    expire_exam,
    finish_exam,
    in_return_session,
    session_days,
)
from content import ai, questions, services
from content.models import (
    Flashcard,
    Generation,
    MockExam,
    MockExamItem,
    ObjectiveAnswer,
    ObjectiveQuestion,
    QuestionCollection,
)
from content.parser import parse_markdown
from django.db import connection
from django.db.models.signals import pre_save
from django.test import Client
from django.utils import timezone
from organization.models import Area, Concept, Subtopic
from organization.owners import owned
from test_generation import api, message  # noqa: F401
from test_mock_exams import choose, make, send, start

CARDS = "## Flashcards\n\n- C1: Frente :: Verso\n"


@pytest.fixture
def subtopic(owner):
    area = Area.objects.create(owner=owner, name="Programação")
    concept = Concept.objects.create(area=area, name="Docker")
    return Subtopic.objects.create(concept=concept, name="Imagens")


# Isolation


def test_rows_of_nobody_are_no_rows(owner, subtopic):
    services.import_content(subtopic, parse_markdown(CARDS))
    assert owned(Flashcard.objects.all(), owner).count() == 1
    # A card reaches its owner by subtopic or by concept, and the unused path is always null.
    assert owned(Flashcard.objects.all(), None).count() == 0


# Cards and the review state


def test_a_reimport_never_overwrites_a_review_saved_meanwhile(subtopic):
    services.import_content(subtopic, parse_markdown(CARDS))
    card = subtopic.flashcards.get()
    later = timezone.now() + timedelta(days=30)

    def rated_meanwhile(sender, instance, **kwargs):
        Flashcard.objects.filter(pk=instance.pk).update(due=later)

    pre_save.connect(rated_meanwhile, sender=Flashcard)
    try:
        services.import_content(subtopic, parse_markdown(CARDS.replace("Verso", "Outro verso")))
    finally:
        pre_save.disconnect(rated_meanwhile, sender=Flashcard)

    card.refresh_from_db()
    assert (card.back, card.due) == ("Outro verso", later)


def test_a_rating_starts_from_the_saved_state_not_from_the_one_it_was_handed(subtopic):
    services.import_content(subtopic, parse_markdown(CARDS))
    subtopic.flashcards.update(state=Flashcard.State.ACTIVE)
    one_tab, other_tab = subtopic.flashcards.get(), subtopic.flashcards.get()
    now = timezone.now()

    services.rate_card(one_tab, "good", now=now, enable_fuzzing=False)
    services.rate_card(other_tab, "good", now=now + timedelta(minutes=11), enable_fuzzing=False)

    # Good twice leaves the learning steps; from the first tab's stale state it would not.
    assert (other_tab.due - now).days >= 1


def test_a_card_taken_out_of_review_in_another_tab_is_not_rated(subtopic):
    services.import_content(subtopic, parse_markdown(CARDS))
    subtopic.flashcards.update(state=Flashcard.State.ACTIVE)
    stale = subtopic.flashcards.get()
    services.report_card(subtopic.flashcards.get())

    with pytest.raises(ValueError, match="não está ativo"):
        services.rate_card(stale, "good")
    assert not stale.reviews.exists()


# Generation: what was paid for is kept or counted


def job_for(owner):
    return Generation.objects.create(
        owner=owner,
        kind="questions",
        params={"discipline": "Direito", "subject": "Atos", "board": "", "format": "true_false"},
    )


def item(**changes):
    return {
        "enunciado": "O ato administrativo pode ser revogado.",
        "gabarito": "C",
        "explicacao": "Por conveniência.",
        "base": "Lei 9.784/1999, art. 53",
        "dificuldade": "facil",
        **changes,
    }


def test_one_malformed_question_does_not_take_the_paid_batch_with_it(owner):
    wrong_key, wrong_level = item(gabarito="Certo"), item(dificuldade="intermediario")
    result = ai.Result(
        questions=[item(), wrong_key, wrong_level],
        checks=[{"numero": n, "resposta": "C", "motivo": ""} for n in (1, 2, 3)],
    )

    assert questions.save(job_for(owner), result).startswith("1 de 3 ")
    statuses = ObjectiveQuestion.objects.values_list("status", flat=True)
    assert sorted(statuses) == ["active", "discarded", "discarded"]


@pytest.mark.parametrize("given", [{}, {"questoes": []}])
def test_a_run_cut_before_the_questions_still_counts_what_it_spent(api, given):  # noqa: F811
    _, outcomes = api
    cut = SimpleNamespace(type="tool_use", name="registrar_questoes", input=given)
    outcomes.append(message(cut, stop_reason="max_tokens"))

    with pytest.raises(ai.GenerationError) as error:
        ai.write_questions("x", "choices")
    assert error.value.spent.output_tokens == 2000


def test_an_unexpected_error_in_the_second_call_keeps_the_first_ones_cost(api):  # noqa: F811
    _, outcomes = api
    done = SimpleNamespace(type="tool_use", name="registrar_questoes", input={"questoes": [item()]})
    outcomes += [message(done, stop_reason="tool_use"), RuntimeError("stream broke")]

    with pytest.raises(ai.GenerationError) as error:
        ai.write_questions("x", "true_false")
    assert error.value.spent.output_tokens == 2000


def test_a_run_stopped_at_the_deadline_counts_the_turn_it_was_in(monkeypatch):
    class Stream:
        current_message_snapshot = message()

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def __iter__(self):
            yield "event"

    messages = SimpleNamespace(stream=lambda **kwargs: Stream())
    client = SimpleNamespace(beta=SimpleNamespace(messages=messages))
    monkeypatch.setattr(ai.anthropic, "Anthropic", lambda **kwargs: client)
    monkeypatch.setattr(ai, "DEADLINE", -1)

    with pytest.raises(ai.GenerationError, match="15 minutos") as error:
        ai.generate("x")
    assert error.value.spent.output_tokens == 2000


@pytest.mark.django_db(transaction=True)
def test_a_run_holds_no_database_connection_while_claude_writes(owner, monkeypatch):
    seen = []

    def generate(request):
        seen.append(connection.connection)
        return ai.Result(text="texto", output_tokens=1)

    monkeypatch.setattr(ai, "generate", generate)
    job = Generation.objects.create(owner=owner, request="x")
    services.run_generation(job.pk)

    job.refresh_from_db()
    assert (seen, job.status) == ([None], "done")


# Simulados


def test_the_list_of_simulados_keeps_the_newest(client, owner):
    old = MockExam.objects.create(owner=owner, source="antigo")
    for n in range(20):
        MockExam.objects.create(owner=owner, source=str(n))
    # Rewriting the row moves it to the end of the table, where an unordered read finds it last.
    MockExam.objects.filter(pk=old.pk).update(started_at=timezone.now() - timedelta(days=9))

    sources = [exam["source"] for exam in client.get("/api/mock-exams/").json()]

    assert sources == [str(n) for n in reversed(range(20))]


def test_a_question_reported_and_left_blank_does_not_count(client, owner):
    reported, blank = make(owner), make(owner)
    exam = start(client)
    assert send(client, f"/api/objective-questions/{reported.id}/report/").status_code == 204

    result = send(client, f"/api/mock-exams/{exam['id']}/finish/").json()

    assert (result["result"]["total"], result["result"]["dropped"]) == (1, 1)
    counted = {i["question"]["id"]: i["counted"] for i in result["items"]}
    assert counted == {reported.id: False, blank.id: True}
    assert client.get("/api/mock-exams/").json()[0]["counted"] == 1
    # Reported after the end, a blank stays what it was: a question left unanswered.
    send(client, f"/api/objective-questions/{blank.id}/report/")
    assert client.get(f"/api/mock-exams/{exam['id']}/").json()["result"]["total"] == 1
    assert client.get("/api/mock-exams/").json()[0]["counted"] == 1


def test_a_choice_that_arrives_after_the_end_is_refused_not_dropped(client, owner):
    make(owner)
    exam = start(client)
    stale = MockExamItem.objects.select_related("exam").get(exam_id=exam["id"])
    finish_exam(stale.exam)

    with pytest.raises(ValueError, match="já terminou"):
        choose_in_exam(stale, "A")
    assert MockExamItem.objects.get(pk=stale.pk).choice == ""


def test_an_expired_simulado_counts_on_the_day_it_ended_not_on_the_day_it_is_read(client, owner):
    make(owner)
    exam = start(client, time_limit=30)
    choose(client, exam, 1, "A")
    ended = timezone.now() - timedelta(days=5)
    MockExam.objects.filter(pk=exam["id"]).update(
        started_at=ended - timedelta(minutes=30), ends_at=ended
    )

    client.get("/api/mock-exams/")

    assert session_days(owner) == {timezone.localdate(ended)}
    event = SessionEvent.objects.get(kind="objective")
    assert event.started_at == event.ended_at == event.completed_at == ended
    assert ObjectiveAnswer.objects.get().answered_at == ended
    # Reading the list after days away is not studying: the return session is still there (4.7).
    assert in_return_session(owner)
    assert expire_exam(MockExam.objects.get()).finished_at == ended


# Input nobody types but anyone can send


@pytest.mark.parametrize("url", ["/api/auth/login/", "/api/auth/access/"])
@pytest.mark.parametrize("body", [[], "x", None, 3])
def test_a_body_that_is_not_an_object_is_refused(db, url, body):
    client = Client(raise_request_exception=False)
    response = client.post(url, json.dumps(body), content_type="application/json")
    assert response.status_code == 400


def test_an_odd_digit_in_the_subtopic_filter_is_refused(client):
    client.raise_request_exception = False
    assert client.get("/api/flashcards/", {"subtopic": "²"}).status_code == 400


def test_two_clicks_on_save_make_one_caderno(client, owner, monkeypatch):
    make(owner)
    real = questions.bank

    def meanwhile(*args, **kwargs):
        QuestionCollection.objects.get_or_create(owner=owner, name="Crase")
        return real(*args, **kwargs)

    monkeypatch.setattr(questions, "bank", meanwhile)
    client.raise_request_exception = False
    assert send(client, "/api/question-collections/", {"name": "Crase"}).status_code == 409


# Markdown


def test_a_byte_order_mark_does_not_hide_the_frontmatter():
    parsed = parse_markdown("\ufeff---\nsubtema: Imagens\norigem: claude\n---\n## Objetivo\n\nx\n")
    assert parsed.generated_by == "claude"
    assert [block.kind for block in parsed.blocks] == ["Objetivo"]

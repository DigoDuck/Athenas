"""Gerar com IA in "Novo tema" (DECISIONS.md D-049). No test calls the Anthropic API: the client
or `ai.generate` is replaced in each one.

Written by the agent; `tests/acceptance/` stays Diogo's.
"""

from datetime import datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import anthropic
import httpx2
import pytest
from content import ai, services
from content.models import Generation
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone
from organization.models import Area

BAHIA = ZoneInfo("America/Bahia")
ANSWER = "~~~~markdown\n---\narea: Matemática\n---\n~~~~"


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")


@pytest.fixture
def claude(monkeypatch):
    """`ai.generate` replaced by a list of outcomes, one per run: a Result or an exception."""
    outcomes = []

    def generate(request):
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(ai, "generate", generate)
    # The job runs right after its commit, in the test's own thread and connection.
    monkeypatch.setattr(services, "_spawn", services.run_generation)
    return outcomes


def generate(client, django_capture_on_commit_callbacks, request="Tema: Frações"):
    with django_capture_on_commit_callbacks(execute=True):
        return client.post(
            "/api/generations/", {"request": request}, content_type="application/json"
        )


def result(text=ANSWER):
    return ai.Result(
        text, input_tokens=1000, output_tokens=2000, searches=2, cost_usd=Decimal("0.064")
    )


def test_without_the_key_the_button_is_off_and_says_what_is_missing(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert client.get("/api/generations/").json() == {"enabled": False, "left": 3, "limit": 3}

    response = client.post("/api/generations/", {"request": "x"}, content_type="application/json")

    assert response.status_code == 503
    assert "ANTHROPIC_API_KEY" in response.json()["detail"]
    assert not Generation.objects.exists()


def test_a_run_fills_the_answer_and_logs_its_cost_without_importing_anything(
    client, key, claude, django_capture_on_commit_callbacks
):
    claude.append(result())

    response = generate(client, django_capture_on_commit_callbacks)

    assert response.status_code == 201
    assert response.json()["status"] == "running"
    job = client.get(f"/api/generations/{response.json()['id']}/").json()
    assert (job["status"], job["answer"], job["error"]) == ("done", ANSWER, "")
    saved = Generation.objects.get()
    assert (saved.model, saved.input_tokens, saved.output_tokens, saved.searches) == (
        "claude-opus-5-5",
        1000,
        2000,
        2,
    )
    assert saved.cost_usd == Decimal("0.064")
    assert saved.finished_at is not None
    # The answer only fills the box: the person checks it before anything is created.
    assert not Area.objects.exists()


def test_a_failed_run_says_why_and_keeps_what_it_spent(
    client, key, claude, django_capture_on_commit_callbacks
):
    claude.append(ai.GenerationError("O Claude recusou escrever este tema.", result(text="")))
    claude.append(RuntimeError("boom"))

    first = generate(client, django_capture_on_commit_callbacks).json()
    second = generate(client, django_capture_on_commit_callbacks).json()

    refused = client.get(f"/api/generations/{first['id']}/").json()
    assert (refused["status"], refused["error"]) == (
        "failed",
        "O Claude recusou escrever este tema.",
    )
    assert Generation.objects.get(pk=first["id"]).output_tokens == 2000
    broken = client.get(f"/api/generations/{second['id']}/").json()
    assert (broken["status"], broken["error"]) == (
        "failed",
        "Erro inesperado no servidor. Tente de novo.",
    )


def test_three_runs_a_day_and_a_run_that_wrote_nothing_is_free(
    client, owner, key, claude, django_capture_on_commit_callbacks
):
    claude.extend(
        [
            ai.GenerationError("Não foi possível falar com a Anthropic.", ai.Result()),
            result(),
            ai.GenerationError("Recusou.", result(text="")),
            result(),
        ]
    )
    for _ in range(4):
        assert generate(client, django_capture_on_commit_callbacks).status_code == 201

    response = generate(client, django_capture_on_commit_callbacks)

    assert response.status_code == 429
    assert "3 gerações de hoje" in response.json()["detail"]
    assert client.get("/api/generations/").json()["left"] == 0
    assert Generation.objects.count() == 4


def test_the_quota_starts_again_at_midnight_in_bahia_and_a_dead_run_does_not_count(owner):
    now = datetime(2026, 12, 10, 0, 30, tzinfo=BAHIA)
    yesterday = Generation.objects.create(owner=owner, request="x", status="done", output_tokens=9)
    Generation.objects.filter(pk=yesterday.pk).update(created_at=now - timedelta(hours=1))
    dead = Generation.objects.create(owner=owner, request="x")
    Generation.objects.filter(pk=dead.pk).update(created_at=now - timedelta(minutes=25))
    running = Generation.objects.create(owner=owner, request="x")
    Generation.objects.filter(pk=running.pk).update(created_at=now - timedelta(minutes=5))

    assert services.generations_left(owner, now=now) == 2


def test_a_run_lost_to_a_restart_turns_failed_and_a_late_finish_does_not_revive_it(
    client, owner, claude
):
    job = Generation.objects.create(owner=owner, request="x")
    Generation.objects.filter(pk=job.pk).update(created_at=timezone.now() - timedelta(minutes=21))

    seen = client.get(f"/api/generations/{job.pk}/").json()

    assert (seen["status"], seen["error"]) == ("failed", services.STOPPED)
    claude.append(result())
    services.run_generation(job.pk)
    job.refresh_from_db()
    assert (job.status, job.answer) == ("failed", "")


def test_another_persons_run_is_not_found(client, key):
    other = get_user_model().objects.create_user("bruno")
    job = Generation.objects.create(owner=other, request="x")
    assert client.get(f"/api/generations/{job.pk}/").status_code == 404

    signed_in = Client()
    signed_in.force_login(other)
    assert signed_in.get(f"/api/generations/{job.pk}/").status_code == 200


def test_the_request_carries_a_long_text_of_the_persons_and_nothing_much_larger(
    client, key, claude, django_capture_on_commit_callbacks
):
    claude.append(result())
    # The most the screen lets someone paste (D-064), and a request longer than any it writes.
    request = f"<material>\n{'á' * 60000}\n</material>\n\n{'x' * 15000}"

    accepted = generate(client, django_capture_on_commit_callbacks, request)
    refused = generate(client, django_capture_on_commit_callbacks, "x" * 80001)

    assert accepted.status_code == 201
    assert Generation.objects.get().request == request
    assert refused.status_code == 400


@pytest.mark.django_db(transaction=True)
def test_the_job_runs_in_its_own_thread_and_connection(monkeypatch):
    owner = get_user_model().objects.create_user("thread")
    job = Generation.objects.create(owner=owner, request="x")
    monkeypatch.setattr(ai, "generate", lambda request: result())

    services._spawn(job.pk).join(timeout=10)

    job.refresh_from_db()
    assert (job.status, job.answer) == ("done", ANSWER)


# The client loop, against a fake Anthropic client.


def message(
    *content,
    stop_reason="end_turn",
    model="claude-opus-5-5",
    container=None,
    searches=0,
    cached=(None, None),
):
    written, read = cached
    return SimpleNamespace(
        content=list(content),
        stop_reason=stop_reason,
        model=model,
        container=container and SimpleNamespace(id=container),
        usage=SimpleNamespace(
            input_tokens=1000,
            cache_creation_input_tokens=written,
            cache_read_input_tokens=read,
            output_tokens=2000,
            server_tool_use=SimpleNamespace(web_search_requests=searches),
        ),
    )


def block(type, text=""):
    return SimpleNamespace(type=type, text=text)


class FakeStream:
    def __init__(self, outcome):
        self.outcome = outcome

    def __enter__(self):
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self

    def __exit__(self, *exc):
        return False

    def __iter__(self):
        return iter(())

    def get_final_message(self):
        return self.outcome


@pytest.fixture
def api(monkeypatch):
    """Requests the code sends, and the responses (or errors) the fake API gives back."""
    sent, outcomes = [], []

    def stream(**kwargs):
        sent.append({**kwargs, "messages": list(kwargs["messages"])})
        return FakeStream(outcomes.pop(0))

    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(stream=stream)))
    monkeypatch.setattr(anthropic, "Anthropic", lambda **kwargs: client)
    return sent, outcomes


def test_a_paused_search_resumes_in_the_same_container_and_the_text_is_joined(api):
    sent, outcomes = api
    outcomes.append(
        message(
            block("text", "Vou pesquisar."),
            block("server_tool_use"),
            stop_reason="pause_turn",
            container="c1",
            searches=2,
        )
    )
    outcomes.append(
        message(
            block("web_fetch_tool_result"),
            block("text", "~~~~markdown\nA "),
            block("text", "fração."),
        )
    )

    answer = ai.generate("Tema: Frações")

    assert answer.text == "Vou pesquisar.\n\n~~~~markdown\nA fração."
    assert sent[0]["model"] == "claude-opus-5-5" and "container" not in sent[0]
    assert sent[0]["fallbacks"] == "default"
    assert sent[1]["container"] == "c1"
    assert sent[1]["messages"][-1]["role"] == "assistant"
    assert (answer.input_tokens, answer.output_tokens, answer.searches) == (2000, 4000, 2)
    assert answer.cost_usd == Decimal("0.108")


def test_each_search_rereads_the_request_from_the_cache_and_the_cost_says_so(api):
    sent, outcomes = api
    outcomes.append(message(block("text", "a"), stop_reason="pause_turn", cached=(20000, 0)))
    outcomes.append(message(block("text", "b"), cached=(0, 300000)))

    answer = ai.generate("x")

    assert [call["cache_control"] for call in sent] == [{"type": "ephemeral"}] * 2
    assert answer.input_tokens == 322000
    # Per million: 4 for input, 5 to write the cache, 0.20 to read it, 20 for output.
    assert answer.cost_usd == Decimal("0.008") + Decimal("0.1") + Decimal("0.06") + Decimal("0.08")


def test_text_before_a_refusal_fallback_is_dropped_and_billed_at_the_fallback_price(api):
    _, outcomes = api
    outcomes.append(
        message(
            block("text", "parcial"),
            block("fallback"),
            block("text", "inteira"),
            model="claude-opus-4-8",
        )
    )

    answer = ai.generate("x")

    assert answer.text == "inteira"
    assert answer.cost_usd == Decimal("0.055")


def test_a_refusal_and_an_api_error_become_messages_the_person_can_read(api):
    _, outcomes = api
    outcomes.append(message(stop_reason="refusal"))
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    body = {"error": {"message": "Your credit balance is too low."}}
    outcomes.append(
        anthropic.BadRequestError("bad", response=httpx2.Response(400, request=request), body=body)
    )

    with pytest.raises(ai.GenerationError, match="recusou escrever") as refused:
        ai.generate("x")
    assert refused.value.spent.output_tokens == 2000
    with pytest.raises(ai.GenerationError, match=r"erro 400\). Your credit balance is too low."):
        ai.generate("x")

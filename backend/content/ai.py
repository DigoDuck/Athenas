"""The one call to Claude behind "Gerar com IA" (DECISIONS.md D-049).

Tests replace `generate`, so no test ever reaches the API.
"""

import os
import time
from dataclasses import dataclass
from decimal import Decimal

import anthropic

MODEL = "claude-opus-5-5"
DEADLINE = 15 * 60  # seconds; services.STALE gives up on a job a little after this
RESUMES = 4  # a long search can pause the turn; each resume continues it
SYSTEM = (
    "Você prepara material de estudo para o Athenas. Antes de escrever, pesquise com web_search "
    "e abra com web_fetch as páginas que vai usar, preferindo documentação oficial, leis e outras "
    "fontes primárias. Em Fontes, liste só páginas que você abriu nesta conversa. Responda só com "
    "o que o pedido manda, no formato dele."
)
TOOLS = [
    {"type": "web_search_20260318", "name": "web_search", "max_uses": 8},
    {
        "type": "web_fetch_20260318",
        "name": "web_fetch",
        "max_uses": 10,
        "max_content_tokens": 20000,
    },
]
# US$ per million input and output tokens; a refusal fallback bills at its own model's price.
PRICES = {"claude-opus-5-5": (4, 20), "claude-opus-5": (5, 25), "claude-opus-4-8": (5, 25)}
SEARCH_PRICE = Decimal("0.01")
MILLION = Decimal(1_000_000)


@dataclass
class Result:
    text: str = ""
    model: str = MODEL
    input_tokens: int = 0
    output_tokens: int = 0
    searches: int = 0
    cost_usd: Decimal | None = Decimal(0)

    def add(self, message):
        usage = message.usage
        searches = usage.server_tool_use.web_search_requests if usage.server_tool_use else 0
        self.model = message.model
        self.input_tokens += usage.input_tokens
        self.output_tokens += usage.output_tokens
        self.searches += searches or 0
        price = PRICES.get(message.model)
        if price is None or self.cost_usd is None:
            # shortcut: an unknown model leaves the cost blank; the tokens are still kept.
            self.cost_usd = None
            return
        self.cost_usd += (
            usage.input_tokens * price[0] / MILLION
            + usage.output_tokens * price[1] / MILLION
            + (searches or 0) * SEARCH_PRICE
        )


class GenerationError(Exception):
    """A failure the person can read. `spent` holds what the run used before it."""

    def __init__(self, message, spent):
        super().__init__(message)
        self.spent = spent


def enabled() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def generate(request: str) -> Result:
    """Claude's answer to a "Novo tema" request, written from pages it opens in this run."""
    client = anthropic.Anthropic(timeout=120)
    messages = [{"role": "user", "content": request}]
    spent = Result()
    blocks = []
    extra = {}
    deadline = time.monotonic() + DEADLINE
    try:
        for _ in range(RESUMES + 1):
            with client.beta.messages.stream(
                model=MODEL,
                max_tokens=64000,
                system=SYSTEM,
                messages=messages,
                tools=TOOLS,
                thinking={"type": "adaptive"},
                output_config={"effort": "high"},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                **extra,
            ) as stream:
                for _event in stream:
                    if time.monotonic() > deadline:
                        raise GenerationError(
                            "A geração passou de 15 minutos e foi interrompida. Tente de novo.",
                            spent,
                        )
                message = stream.get_final_message()
            spent.add(message)
            blocks += message.content
            if message.container:
                # The web tools filter results in a container; a resumed turn needs the same one.
                extra = {"container": message.container.id}
            if message.stop_reason != "pause_turn":
                break
            messages.append({"role": "assistant", "content": message.content})
        else:
            raise GenerationError("A pesquisa não terminou. Tente de novo.", spent)
    except anthropic.APIStatusError as e:
        detail = e.body.get("error", {}).get("message", "") if isinstance(e.body, dict) else ""
        raise GenerationError(
            f"A Anthropic recusou o pedido (erro {e.status_code}). {detail}", spent
        ) from e
    except anthropic.APIConnectionError as e:
        raise GenerationError(
            "Não foi possível falar com a Anthropic. Tente de novo.", spent
        ) from e
    if message.stop_reason == "refusal":
        raise GenerationError(
            "O Claude recusou escrever este tema. Mude o tema ou copie o pedido para outra IA.",
            spent,
        )
    spent.text = answer_text(blocks)
    return spent


def answer_text(blocks) -> str:
    """The text blocks in order. Citations split a paragraph into several blocks, which join as
    they are; a tool call between two stretches of text starts a new paragraph. Text written
    before a refusal fallback is the declined model's partial answer, so it goes."""
    stretches = [[]]
    for block in blocks:
        if block.type == "fallback":
            stretches = [[]]
        elif block.type == "text":
            stretches[-1].append(block.text)
        elif block.type != "thinking" and stretches[-1]:
            stretches.append([])
    return "\n\n".join("".join(s) for s in stretches if s).strip()

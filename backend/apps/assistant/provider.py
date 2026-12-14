"""LLM provider adapter. The domain code sees only `GroundedAnswerProvider`; the Claude API is one implementation.

The API key is read from the environment by the SDK and never stored, logged or returned.
"""

import json
import logging
import os
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from django.conf import settings

log = logging.getLogger(__name__)

# USD per million tokens (input, output), Anthropic first-party rates as of 2026-11. Re-check before relying on them.
PRICES: dict[str, tuple[Decimal, Decimal]] = {
    "claude-opus-5-5": (Decimal("4"), Decimal("20")),
    "claude-sonnet-5-5": (Decimal("2"), Decimal("10")),
    "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.50")),
    "claude-fable-5-2": (Decimal("8"), Decimal("40")),
}
# Models that accept server-side refusal fallbacks with the "default" routing.
FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2"}
FALLBACK_BETA = "server-side-fallback-2026-07-01"

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "insufficient_evidence": {"type": "boolean"},
        "sentences": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "sources": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["text", "sources"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["insufficient_evidence", "sentences"],
    "additionalProperties": False,
}


class ProviderError(Exception):
    def __init__(
        self, message: str, request_id: str = "", model: str = "", input_tokens: int = 0, output_tokens: int = 0
    ):
        super().__init__(message)
        self.request_id = request_id
        # A call that completed but was unusable (cut off, malformed) was still billed.
        self.model, self.input_tokens, self.output_tokens = model, input_tokens, output_tokens


@dataclass
class ProviderResult:
    status: str  # "ok" | "refused"
    data: dict | None
    model: str
    input_tokens: int
    output_tokens: int
    request_id: str


class GroundedAnswerProvider(Protocol):
    name: str
    model: str

    def answer(self, system: str, user: str, max_tokens: int) -> ProviderResult: ...


def price(model: str) -> tuple[Decimal, Decimal] | None:
    pin, pout = os.environ.get("IRA_AI_PRICE_INPUT"), os.environ.get("IRA_AI_PRICE_OUTPUT")
    if pin and pout:
        return Decimal(pin), Decimal(pout)
    return PRICES.get(model)


def cost(model: str, input_tokens: int, output_tokens: int) -> Decimal:
    p = price(model) or price(settings.IRA_AI_MODEL)
    if not p:
        return Decimal(0)
    return (Decimal(input_tokens) * p[0] + Decimal(output_tokens) * p[1]) / Decimal(1_000_000)


def configured() -> tuple[bool, str]:
    if settings.IRA_AI_PROVIDER != "anthropic":
        return False, "No AI provider is configured. Evidence search works; generated answers are off."
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return False, "IRA_AI_PROVIDER is anthropic but ANTHROPIC_API_KEY is not set in the server environment."
    if not price(settings.IRA_AI_MODEL):
        return False, f"No price is known for {settings.IRA_AI_MODEL}; set IRA_AI_PRICE_INPUT and IRA_AI_PRICE_OUTPUT."
    return True, f"Answers come from {settings.IRA_AI_MODEL} via the Claude API, using only passages from your library."


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, client=None):
        self.model = settings.IRA_AI_MODEL
        if client is None:
            import anthropic

            client = anthropic.Anthropic(timeout=90.0, max_retries=2)
        self.client = client

    def answer(self, system: str, user: str, max_tokens: int) -> ProviderResult:
        import anthropic

        kwargs = {
            "model": self.model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": user}],
            "output_config": {
                "effort": settings.IRA_AI_EFFORT,
                "format": {"type": "json_schema", "schema": ANSWER_SCHEMA},
            },
        }
        if self.model in FALLBACK_MODELS:
            kwargs.update(betas=[FALLBACK_BETA], fallbacks="default")
        try:
            r = self.client.beta.messages.create(**kwargs)
        except anthropic.AuthenticationError as e:
            raise ProviderError("The Claude API rejected the API key.", getattr(e, "request_id", "") or "") from e
        except anthropic.PermissionDeniedError as e:
            raise ProviderError("The API key is not allowed to use this model.") from e
        except anthropic.NotFoundError as e:
            raise ProviderError(f"Model {self.model} was not found.") from e
        except anthropic.RateLimitError as e:
            raise ProviderError("The Claude API is rate limiting or the account has no credit left.") from e
        except anthropic.APIStatusError as e:
            raise ProviderError(f"The Claude API returned an error ({e.status_code}).") from e
        except anthropic.APIConnectionError as e:
            raise ProviderError("Could not reach the Claude API (network or timeout).") from e
        rid = getattr(r, "_request_id", "") or ""
        usage = r.usage
        in_tok = (
            (usage.input_tokens or 0)
            + (getattr(usage, "cache_creation_input_tokens", 0) or 0)
            + (getattr(usage, "cache_read_input_tokens", 0) or 0)
        )
        out_tok = usage.output_tokens or 0
        log.info("assistant call", extra={"request_id": rid, "model": r.model, "in": in_tok, "out": out_tok})
        if r.stop_reason == "refusal":
            return ProviderResult("refused", None, r.model, in_tok, out_tok, rid)
        if r.stop_reason == "max_tokens":
            raise ProviderError(
                "The answer was cut off at the output limit; ask a narrower question.", rid, r.model, in_tok, out_tok
            )
        text = next((b.text for b in r.content if b.type == "text"), "")
        try:
            data = json.loads(text)
        except ValueError as e:
            raise ProviderError("The model returned malformed output.", rid, r.model, in_tok, out_tok) from e
        return ProviderResult("ok", data, r.model, in_tok, out_tok, rid)


def get_provider() -> GroundedAnswerProvider:
    return AnthropicProvider()

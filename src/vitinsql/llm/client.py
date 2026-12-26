"""Chat client (DeepSeek, OpenAI) with a hard budget per provider.

Endpoints and public token prices live in `configs/providers.yaml`. The budget amounts live in
`configs/budget.local.yaml`, a local file that is never committed; without it no paid call is
made. Every call is written to a JSONL ledger (`data/cost_ledger.jsonl`, also local) with the
provider, the token counts the API reports in `usage` and the dollar cost computed from the
prices. Before each call the client sums that provider's ledger entries and refuses to go on once
its `stop_at_usd` would be crossed, so each budget holds even across separate runs.

The API key is read from the environment (or `.env`) inside this module and is never logged,
printed or stored.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict


class Price(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input_cache_hit: float
    input_cache_miss: float
    output: float


class DeepSeekConfig(BaseModel):
    """Settings of one paid provider (the name is historical: OpenAI uses it too)."""

    model_config = ConfigDict(extra="forbid")

    provider: str = "deepseek"  # ledger key: each provider has its own budget
    base_url: str
    api_key_env: str
    models: dict[str, str]
    pricing: dict[str, Price]
    offpeak_discount: float = 1.0
    peak_hours_utc: list[tuple[int, int]] = []
    rate_limit_rps: float | None = None
    budget_usd: float | None = None  # from configs/budget.local.yaml (not committed)
    stop_at_usd: float | None = None
    # Request shape, which differs per provider: extra JSON fields (e.g. thinking off), the name
    # of the output-length parameter, and whether `temperature` may be sent at all.
    extra_body: dict[str, Any] | None = None
    max_tokens_param: str = "max_tokens"
    send_temperature: bool = True

    def model_id(self, name: str) -> str:
        """Accept an alias from `models` (e.g. `flash`) or a model id with a price."""
        model = self.models.get(name, name)
        if model not in self.pricing:
            raise ValueError(f"no verified price for model '{model}' in configs/providers.yaml")
        return model


PAID_PROVIDERS = ("deepseek", "openai")
BUDGET_KEYS = ("budget_usd", "stop_at_usd")


def load_provider_config(
    provider: str = "deepseek",
    path: str | Path = "configs/providers.yaml",
    budget_path: str | Path | None = None,
) -> DeepSeekConfig:
    """Provider settings, with the budget read from a local file next to `path`.

    `budget_path` defaults to `budget.local.yaml` in the same folder. A missing file or provider
    entry leaves the budget unset, and the client then refuses every paid call.
    """
    if provider not in PAID_PROVIDERS:
        raise ValueError(f"unknown provider '{provider}', expected one of {PAID_PROVIDERS}")
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    settings = dict(raw[provider])
    budget_file = Path(budget_path) if budget_path else Path(path).with_name("budget.local.yaml")
    if budget_file.exists():
        local = (yaml.safe_load(budget_file.read_text(encoding="utf-8")) or {}).get(provider) or {}
        settings.update({k: local[k] for k in BUDGET_KEYS if k in local})
    return DeepSeekConfig(provider=provider, **settings)


def load_deepseek_config(path: str | Path = "configs/providers.yaml") -> DeepSeekConfig:
    return load_provider_config("deepseek", path)


class BudgetExceeded(RuntimeError):
    """Raised before a call that could push the recorded spend past `stop_at_usd`."""


def is_peak(now: datetime, peak_hours_utc: list[tuple[int, int]]) -> bool:
    """DeepSeek's peak windows apply Monday to Friday only, hours in UTC, end exclusive."""
    now = now.astimezone(UTC)
    if now.weekday() >= 5:
        return False
    return any(start <= now.hour < end for start, end in peak_hours_utc)


def call_cost(cfg: DeepSeekConfig, model: str, usage: dict[str, int], peak: bool) -> float:
    """Dollar cost of one call from the `usage` token counts."""
    price = cfg.pricing[model]
    hit = usage.get("prompt_cache_hit_tokens", 0)
    miss = usage.get("prompt_cache_miss_tokens", usage.get("prompt_tokens", 0) - hit)
    out = usage.get("completion_tokens", 0)
    dollars = (hit * price.input_cache_hit + miss * price.input_cache_miss
               + out * price.output) / 1_000_000
    return dollars if peak else dollars * cfg.offpeak_discount


class CostLedger:
    """Append-only JSONL record of every paid call; the sum of `cost_usd` is the spend so far."""

    def __init__(self, path: str | Path = "data/cost_ledger.jsonl") -> None:
        self.path = Path(path)

    def spent(self, provider: str | None = None) -> float:
        """Total recorded spend, or only one provider's (entries without one are DeepSeek)."""
        if not self.path.exists():
            return 0.0
        total = 0.0
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entry = json.loads(line)
                if provider is None or entry.get("provider", "deepseek") == provider:
                    total += float(entry["cost_usd"])
        return total

    def record(self, entry: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def flatten_usage(usage: dict[str, Any]) -> dict[str, int]:
    """Top-level token counts, plus OpenAI's nested cached-prompt count under DeepSeek's name."""
    flat = {k: v for k, v in usage.items() if isinstance(v, int)}
    details = usage.get("prompt_tokens_details") or {}
    cached = details.get("cached_tokens") if isinstance(details, dict) else None
    if isinstance(cached, int) and "prompt_cache_hit_tokens" not in flat:
        flat["prompt_cache_hit_tokens"] = cached
    return flat


# transport(model, messages, max_tokens, temperature) -> (text, usage)
Transport = Callable[[str, list[dict[str, str]], int, float], tuple[str, dict[str, int]]]


def _openai_transport(cfg: DeepSeekConfig) -> Transport:
    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv(".env")
    key = os.environ.get(cfg.api_key_env)
    if not key:
        raise RuntimeError(f"{cfg.api_key_env} is not set (put it in .env, never in code)")
    # Long runs meet the odd 5xx or timeout; the SDK waits longer before each retry.
    client = OpenAI(base_url=cfg.base_url, api_key=key, max_retries=6, timeout=60)

    def send(model: str, messages: list[dict[str, str]], max_tokens: int,
             temperature: float) -> tuple[str, dict[str, int]]:
        kwargs: dict[str, Any] = {cfg.max_tokens_param: max_tokens}
        if cfg.send_temperature:
            kwargs["temperature"] = temperature
        resp = client.chat.completions.create(
            model=model,
            messages=messages,  # type: ignore[arg-type]
            extra_body=cfg.extra_body,
            **kwargs,
        )
        usage = resp.usage.model_dump() if resp.usage else {}
        return resp.choices[0].message.content or "", flatten_usage(usage)

    return send


class DeepSeekClient:
    """Budget-checked chat calls. Pass `transport` in tests to avoid the network."""

    def __init__(
        self,
        cfg: DeepSeekConfig,
        model: str = "flash",
        ledger: CostLedger | None = None,
        transport: Transport | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.cfg = cfg
        self.model = cfg.model_id(model)
        self.ledger = ledger or CostLedger()
        self._transport = transport
        self._clock = clock
        self.run_cost = 0.0

    def chat(
        self,
        messages: list[dict[str, str]],
        purpose: str,
        max_tokens: int = 256,
        temperature: float = 0.7,
    ) -> str:
        spent = self.ledger.spent(self.cfg.provider)
        price = self.cfg.pricing[self.model]
        worst_case = max_tokens * price.output / 1_000_000  # output alone, peak price
        if self.cfg.stop_at_usd is None:
            raise BudgetExceeded(
                f"no budget set for {self.cfg.provider}: add it to configs/budget.local.yaml"
            )
        if spent + worst_case >= self.cfg.stop_at_usd:
            raise BudgetExceeded(
                f"recorded spend ${spent:.4f} is at the stop line ${self.cfg.stop_at_usd:.2f}"
            )
        if self._transport is None:
            self._transport = _openai_transport(self.cfg)
        now = self._clock()
        text, usage = self._transport(self.model, messages, max_tokens, temperature)
        peak = is_peak(now, self.cfg.peak_hours_utc)
        cost = call_cost(self.cfg, self.model, usage, peak)
        self.run_cost += cost
        self.ledger.record({
            "time_utc": now.astimezone(UTC).isoformat(timespec="seconds"),
            "provider": self.cfg.provider,
            "model": self.model,
            "purpose": purpose,
            "peak": peak,
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "prompt_cache_hit_tokens": usage.get("prompt_cache_hit_tokens", 0),
            "prompt_cache_miss_tokens": usage.get(
                "prompt_cache_miss_tokens",
                usage.get("prompt_tokens", 0) - usage.get("prompt_cache_hit_tokens", 0)),
            "completion_tokens": usage.get("completion_tokens", 0),
            "cost_usd": round(cost, 8),
        })
        return text

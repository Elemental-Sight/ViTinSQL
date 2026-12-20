"""DeepSeek chat client with a hard budget, driven by `configs/providers.yaml`.

Every call is written to a JSONL ledger (`data/cost_ledger.jsonl`) with the token counts the API
reports in `usage` and the dollar cost computed from the configured prices. Before each call the
client sums the ledger and refuses to go on once `stop_at_usd` would be crossed, so the project
budget holds even across separate runs.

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
    model_config = ConfigDict(extra="forbid")

    base_url: str
    api_key_env: str
    models: dict[str, str]
    pricing: dict[str, Price]
    offpeak_discount: float = 1.0
    peak_hours_utc: list[tuple[int, int]] = []
    rate_limit_rps: float | None = None
    budget_usd: float
    stop_at_usd: float

    def model_id(self, name: str) -> str:
        """Accept an alias from `models` (e.g. `flash`) or a model id with a price."""
        model = self.models.get(name, name)
        if model not in self.pricing:
            raise ValueError(f"no verified price for model '{model}' in configs/providers.yaml")
        return model


def load_deepseek_config(path: str | Path = "configs/providers.yaml") -> DeepSeekConfig:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return DeepSeekConfig(**raw["deepseek"])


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

    def spent(self) -> float:
        if not self.path.exists():
            return 0.0
        total = 0.0
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                total += float(json.loads(line)["cost_usd"])
        return total

    def record(self, entry: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


# transport(model, messages, max_tokens, temperature) -> (text, usage)
Transport = Callable[[str, list[dict[str, str]], int, float], tuple[str, dict[str, int]]]


def _openai_transport(cfg: DeepSeekConfig) -> Transport:
    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv()
    key = os.environ.get(cfg.api_key_env)
    if not key:
        raise RuntimeError(f"{cfg.api_key_env} is not set (put it in .env, never in code)")
    client = OpenAI(base_url=cfg.base_url, api_key=key)

    def send(model: str, messages: list[dict[str, str]], max_tokens: int,
             temperature: float) -> tuple[str, dict[str, int]]:
        resp = client.chat.completions.create(
            model=model,
            messages=messages,  # type: ignore[arg-type]
            max_tokens=max_tokens,
            temperature=temperature,
            # Non-thinking mode: no paid reasoning tokens (DeepSeek docs, thinking_mode guide).
            extra_body={"thinking": {"type": "disabled"}},
        )
        usage = resp.usage.model_dump() if resp.usage else {}
        flat = {k: v for k, v in usage.items() if isinstance(v, int)}
        return resp.choices[0].message.content or "", flat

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
        spent = self.ledger.spent()
        price = self.cfg.pricing[self.model]
        worst_case = max_tokens * price.output / 1_000_000  # output alone, peak price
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
            "provider": "deepseek",
            "model": self.model,
            "purpose": purpose,
            "peak": peak,
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "prompt_cache_hit_tokens": usage.get("prompt_cache_hit_tokens", 0),
            "prompt_cache_miss_tokens": usage.get("prompt_cache_miss_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
            "cost_usd": round(cost, 8),
        })
        return text

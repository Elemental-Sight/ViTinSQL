"""Typed settings for SFT, loaded from `configs/sft.yaml`."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field


class LoraConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    r: int = 16
    alpha: int = 16
    dropout: float = 0.0


class SftConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a typo in the YAML must fail loudly

    base_model: str = "unsloth/Qwen3.5-2B"
    tokenizer_name: str = "Qwen/Qwen3.5-2B"
    train_file: Path = Path("data/processed/train.jsonl")
    dev_file: Path = Path("data/processed/dev_in_domain.jsonl")
    output_dir: Path = Path("outputs/vitinsql-2b-sft")
    hub_repo: str | None = None  # e.g. "<user>/vitinsql-2b-sft"; the token is entered at runtime

    # Samples longer than this are dropped, never truncated: a cut schema or SQL teaches nothing.
    max_seq_length: int = Field(3072, gt=0)
    load_in_4bit: bool = False
    lora: LoraConfig = LoraConfig()

    epochs: float = 2.0
    learning_rate: float = 2e-4
    per_device_batch_size: int = 2
    grad_accum_steps: int = 8
    warmup_steps: int = 10
    weight_decay: float = 0.01
    seed: int = 3407
    max_steps: int = -1  # >0 overrides epochs, for smoke runs


def load_sft_config(path: str | Path) -> SftConfig:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return SftConfig(**raw)

"""Typed settings for SFT (`configs/sft*.yaml`) and GRPO (`configs/grpo.yaml`)."""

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


class GrpoConfig(BaseModel):
    """Not named after TRL's `GRPOConfig` field for field; notebook 04 does the mapping."""

    model_config = ConfigDict(extra="forbid")

    sft_config: str = "sft_v2_1.yaml"
    train_file: Path = Path("data/processed/train_rl.jsonl")
    output_dir: Path = Path("outputs/vitinsql-2b-grpo")

    max_prompt_length: int = Field(2048, gt=0)
    max_completion_length: int = Field(256, gt=0)
    num_generations: int = Field(4, ge=2)  # GRPO compares answers, so it needs at least two
    questions_per_step: int = Field(4, gt=0)
    temperature: float = Field(1.0, gt=0)

    learning_rate: float = 5e-6
    max_steps: int = Field(300, gt=0)
    warmup_steps: int = 10
    max_grad_norm: float = 0.1
    beta: float = 0.0
    seed: int = 3407


def load_grpo_config(path: str | Path) -> GrpoConfig:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return GrpoConfig(**raw)


def load_sft_config(path: str | Path) -> SftConfig:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return SftConfig(**raw)

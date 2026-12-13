"""Typed settings for the dataset build, loaded from `configs/data.yaml`."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict


class DataConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a typo in the YAML must fail loudly

    spider_root: Path
    vispider_dir: Path
    output_dir: Path
    exclude_translation_methods: list[str] = ["gpt"]
    drop_empty_train: bool = True
    drop_empty_dev: bool = True
    normalize_sql: bool = True
    timeout_s: float = 5.0
    sample_rows: int = 3

    @property
    def db_root(self) -> Path:
        return self.spider_root / "database"


def load_data_config(path: str | Path) -> DataConfig:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return DataConfig(**raw)

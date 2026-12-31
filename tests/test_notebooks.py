"""The notebooks cannot run here (no GPU), so check what can be checked: they parse, every code
cell compiles, they carry no outputs or secrets, and every `vitinsql` import they use exists."""

from __future__ import annotations

import ast
import importlib
import json
import re
from pathlib import Path

import pytest

NOTEBOOKS = sorted((Path(__file__).resolve().parents[1] / "notebooks").glob("*.ipynb"))


def _code_cells(path: Path) -> list[str]:
    nb = json.loads(path.read_text(encoding="utf-8"))
    return ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]


def _plain_python(cell: str) -> str:
    """Drop IPython-only lines (`%%magic`, `!shell`) so the rest can be parsed."""
    lines = []
    for ln in cell.splitlines():
        body = ln.lstrip()
        if body.startswith("%%"):
            continue
        # keep the indentation so an `if:` whose body was a shell line still parses
        lines.append(ln[: len(ln) - len(body)] + "pass" if body.startswith("!") else ln)
    return "\n".join(lines) or "pass"


def test_notebooks_exist() -> None:
    assert [p.name for p in NOTEBOOKS] == [
        "01_baseline.ipynb", "02_sft.ipynb", "03_eval_ood.ipynb", "04_grpo.ipynb",
        "05_gguf.ipynb",
    ]


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.name)
def test_code_cells_compile(path: Path) -> None:
    for i, cell in enumerate(_code_cells(path)):
        compile(_plain_python(cell), f"{path.name}[cell {i}]", "exec")


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.name)
def test_no_outputs_or_secrets(path: Path) -> None:
    raw = path.read_text(encoding="utf-8")
    nb = json.loads(raw)
    assert all(c.get("outputs", []) == [] for c in nb["cells"] if c["cell_type"] == "code")
    assert not re.search(r"hf_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|\"key\"\s*:", raw)


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.name)
def test_project_imports_resolve(path: Path) -> None:
    """`from vitinsql.x import a, b` in a notebook must name things that really exist."""
    for cell in _code_cells(path):
        for node in ast.walk(ast.parse(_plain_python(cell))):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("vitinsql"):
                mod = importlib.import_module(node.module)
                for alias in node.names:
                    assert hasattr(mod, alias.name), f"{node.module} has no {alias.name}"

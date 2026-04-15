from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def examples_root() -> Path:
    return ROOT / "examples"


def load_example(name: str) -> tuple[dict, dict | None]:
    base = ROOT / "examples" / name
    circ = json.loads((base / "circuit.json").read_text(encoding="utf-8"))
    exp_path = base / "expected.json"
    exp = json.loads(exp_path.read_text(encoding="utf-8")) if exp_path.exists() else None
    return circ, exp

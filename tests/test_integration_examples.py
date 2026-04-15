from __future__ import annotations

import json
from pathlib import Path

import pytest

from circuit_reasoning.engine import CircuitReasoningEngine

ROOT = Path(__file__).resolve().parents[1]

EXAMPLE_NAMES = sorted(
    d.name for d in (ROOT / "examples").iterdir() if d.is_dir() and (d / "circuit.json").is_file()
)


def _get_path(obj: dict, path: str):
    cur: object = obj
    for part in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


@pytest.mark.parametrize("name", EXAMPLE_NAMES)
def test_example_gold(name: str):
    base = ROOT / "examples" / name
    circ = json.loads((base / "circuit.json").read_text(encoding="utf-8"))
    exp = json.loads((base / "expected.json").read_text(encoding="utf-8"))
    rep = CircuitReasoningEngine().analyze(circ)
    got_types = sorted({b.block_type for b in rep.blocks})
    exp_types = sorted(set(exp.get("block_types", [])))
    assert got_types == exp_types, f"{name}: expected block types {exp_types}, got {got_types}"

    for chk in exp.get("calculations_checks", []):
        bt = chk["block_type"]
        block = next((b for b in rep.blocks if b.block_type == bt), None)
        assert block is not None, f"{name}: missing block {bt}"
        val = _get_path(block.model_dump(), chk["path"])
        assert val is not None
        assert chk["min"] <= float(val) <= chk["max"], f"{name}: {chk['path']}={val}"

    codes = {w.code for w in rep.warnings}
    if "warning_codes" in exp:
        for c in exp["warning_codes"]:
            assert c in codes, f"{name}: expected warning {c}, have {codes}"
    if "warning_codes_contains" in exp:
        for c in exp["warning_codes_contains"]:
            assert any(c in x for x in codes), f"{name}: expected warning containing {c}"

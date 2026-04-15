"""Compute measurable evaluation metrics from gold examples."""

from __future__ import annotations

import json
from pathlib import Path

from circuit_reasoning.engine import CircuitReasoningEngine


def _example_dirs(root: Path) -> list[Path]:
    return sorted(d for d in root.iterdir() if d.is_dir() and (d / "circuit.json").is_file() and (d / "expected.json").is_file())


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    ex_root = root / "examples"
    eng = CircuitReasoningEngine()

    tp = fp = fn = 0
    warn_hit = 0
    warn_total = 0
    parse_failures = 0
    ambiguous_blocks = 0
    total_blocks = 0
    total_examples = 0

    for d in _example_dirs(ex_root):
        total_examples += 1
        try:
            circ = json.loads((d / "circuit.json").read_text(encoding="utf-8"))
            exp = json.loads((d / "expected.json").read_text(encoding="utf-8"))
            rep = eng.analyze(circ)
        except Exception:
            parse_failures += 1
            continue

        got = {b.block_type for b in rep.blocks}
        want = set(exp.get("block_types", []))
        tp += len(got & want)
        fp += len(got - want)
        fn += len(want - got)

        codes = {w.code for w in rep.warnings}
        want_warn = set(exp.get("warning_codes", []))
        for needle in exp.get("warning_codes_contains", []):
            want_warn.add(needle)
        warn_total += len(want_warn)
        for w in want_warn:
            if w in codes or any(w in c for c in codes):
                warn_hit += 1

        for b in rep.blocks:
            total_blocks += 1
            if b.alternative_interpretations or b.rejected_hypotheses:
                ambiguous_blocks += 1

    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    warn_rate = warn_hit / warn_total if warn_total else 1.0
    amb_rate = ambiguous_blocks / total_blocks if total_blocks else 0.0

    print("Circuit Reasoning Engine - evaluation report")
    print(f"examples_total: {total_examples}")
    print(f"parse_failures: {parse_failures}")
    print(f"block_precision: {prec:.3f}")
    print(f"block_recall: {rec:.3f}")
    print(f"warning_hit_rate: {warn_rate:.3f}")
    print(f"ambiguity_block_ratio: {amb_rate:.3f}")
    print(f"counts(tp, fp, fn): {tp}, {fp}, {fn}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

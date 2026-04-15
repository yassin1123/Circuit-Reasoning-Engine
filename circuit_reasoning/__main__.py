"""python -m circuit_reasoning [--demo] [--json path] [circuit.json] [--md-only]"""

from __future__ import annotations

import argparse
import json
import sys

from circuit_reasoning.engine import CircuitReasoningEngine
from circuit_reasoning.models import report_to_json_dict


def _demo_circuit() -> dict:
    return {
        "metadata": {"title": "Demo: non-inverting amp + RC LPF"},
        "ground_net": "gnd",
        "components": [
            {
                "id": "U1",
                "type": "opamp",
                "pins": [
                    {"name": "+", "node": "vin"},
                    {"name": "-", "node": "ninv"},
                    {"name": "out", "node": "vout"},
                ],
            },
            {"id": "R1", "type": "resistor", "value": "100k", "pins": ["vout", "ninv"]},
            {"id": "R2", "type": "resistor", "value": "10k", "pins": ["ninv", "gnd"]},
            {"id": "R3", "type": "resistor", "value": "1k", "pins": ["sig", "vmid"]},
            {"id": "C1", "type": "capacitor", "value": "100nF", "pins": ["vmid", "gnd"]},
        ],
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Circuit Reasoning Engine (MVP)")
    p.add_argument("--demo", action="store_true", help="Run built-in demo circuit")
    p.add_argument("--json", type=str, default=None, help="Path to circuit JSON file")
    p.add_argument(
        "circuit_json",
        nargs="?",
        default=None,
        metavar="circuit.json",
        help="Path to circuit JSON (positional alternative to --json)",
    )
    p.add_argument("--md-only", action="store_true", help="Print markdown summary only")
    args = p.parse_args()

    eng = CircuitReasoningEngine()
    path = args.json or args.circuit_json
    if args.demo:
        rep = eng.analyze(_demo_circuit())
    elif path:
        if not str(path).lower().endswith(".json"):
            p.error("Circuit file should be a .json document.")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        rep = eng.analyze(data)
    else:
        rep = eng.analyze(_demo_circuit())

    if args.md_only:
        sys.stdout.write(rep.markdown)
        sys.stdout.write("\n")
        return

    sys.stdout.write(rep.markdown)
    sys.stdout.write("\n\n--- structured JSON ---\n")
    sys.stdout.write(json.dumps(report_to_json_dict(rep), indent=2))
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()

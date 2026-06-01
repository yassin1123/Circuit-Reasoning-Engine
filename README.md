# Circuit Reasoning Engine

Deterministic circuit analysis for legacy and mixed-signal netlists.

This project turns raw connectivity into auditable engineering insight:
**input normalization -> graph reasoning -> motif detection -> confidence + warnings -> reports + visualization**.

**The current production Substrate/Tracer codebase is private because it contains proprietary product logic and active design-partner work. This public repository contains the earlier deterministic circuit reasoning engine and technical foundation used to demonstrate the core primitive**.

---

## Why this project

Most circuit tools either:
- parse topology but provide weak interpretation, or
- generate narrative output without traceable evidence.

Circuit Reasoning Engine is designed to be **deterministic-first and explainable**:
- every detected block includes evidence and assumptions,
- confidence is explicit and inspectable,
- warnings and alternatives are preserved in structured output.

---

## Highlights

- **Deterministic core** (no LLM dependency in detection path)
- **Functional motif detection** across passive, op-amp, transistor, MOSFET, and protection/power sketches
- **Context-aware confidence** with ambiguity and overlap penalties
- **Three report modes**: machine, customer, full
- **Interactive web demo** with:
  - workstation layout (input rail / graph canvas / inspector),
  - block-to-graph highlighting,
  - warnings + modernization recommendations,
  - report preview tabs and export
- **Gold examples + tests + eval report metrics**

See supported motifs in [docs/supported_motifs.md](docs/supported_motifs.md).

---

## Demo

Run locally:

```bash
uvicorn demo.app:app --reload --port 8765
```

Then open [http://127.0.0.1:8765](http://127.0.0.1:8765).

The demo serves both frontend and backend from the same app.  
More details: [demo/README.md](demo/README.md).

---

## Quick start

```bash
pip install -r requirements.txt
# optional editable install
pip install -e ".[dev,demo]"

# run tests
pytest -q

# run CLI demo
python -m circuit_reasoning --demo

# analyze a file (positional or --json)
python -m circuit_reasoning examples/rc_lpf/circuit.json
python -m circuit_reasoning --json examples/rc_lpf/circuit.json
```

---

## Programmatic usage

```python
from circuit_reasoning import analyze_circuit, report_to_json_dict

data = {
    "metadata": {"title": "RC low-pass"},
    "ground_net": "gnd",
    "components": [
        {"id": "R1", "type": "resistor", "value": "1k", "pins": ["in", "out"]},
        {"id": "C1", "type": "capacitor", "value": "100nF", "pins": ["out", "gnd"]},
    ],
}

rep = analyze_circuit(data)
print(rep.markdown_concise)

machine = report_to_json_dict(rep, mode="machine")
customer = report_to_json_dict(rep, mode="customer")
full = report_to_json_dict(rep, mode="full")
```

---

## Output shape (full mode)

Full mode includes:
- core graph and rails
- detected blocks and warnings
- confidence and trust fields
- markdown snippets
- Cytoscape graph payload for UI

Notable trust fields:
- `confidence`
- `input_quality_score`
- `analysis_completeness_score`
- `limiting_factors`

---

## Architecture

```mermaid
flowchart LR
  inputData["JSON or minimal SPICE"] --> normalize["normalize + validate"]
  normalize --> graphBuild["bipartite graph + rails"]
  graphBuild --> motifs["motif detection + conflict suppression"]
  motifs --> confidence["confidence refinement"]
  confidence --> warnings["warning synthesis"]
  warnings --> reports["machine/customer/full reports"]
  reports --> demoUI["demo UI / exports"]
```

Deep dive: [docs/architecture.md](docs/architecture.md)

---

## Evaluation and quality

Gold fixtures live under `examples/*` (`circuit.json` + `expected.json`).

Run:

```bash
python -m eval.harness
python -m eval.report
```

`eval.report` prints:
- total examples
- parse failures
- block precision / recall
- warning hit rate
- ambiguity block ratio

---

## Repository structure

```text
circuit_reasoning/   core engine, motifs, confidence, reporting
demo/                FastAPI app + static workstation UI
examples/            gold fixtures
tests/               integration and regression tests
eval/                harness + metrics report
docs/                architecture and motif docs
```

---

## Current limitations

- SPICE parsing is intentionally minimal (two-terminal subset)
- rail/signal interpretation remains heuristic (not SPICE simulation)
- no native schematic image extraction in the core path
- some motifs are conservative by design to reduce overclaiming

---

## Roadmap

- richer input adapters (KiCad/extraction JSON variants)
- deeper motif library coverage
- stronger calibration and confidence diagnostics
- hosted demo + benchmark tracking

---

## Contributing

Contributions are welcome.

Suggested flow:
1. add/update an example fixture,
2. add/update expected behavior in tests,
3. run `pytest -q` and `python -m eval.report`,
4. submit PR with rationale and impact notes.

---

## License

MIT. See [LICENSE](LICENSE).

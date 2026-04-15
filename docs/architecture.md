# Architecture

## Pipeline

1. **normalize** (`normalize.py`) — JSON or SPICE to `CircuitDocument`.
2. **canonicalize_ground_nets** (`validation.py`) — merge GND/AGND/VSS aliases to `ground_net`.
3. **validate_document** — structural warnings (duplicate IDs, pin counts, unknown types).
4. **build_circuit_graph** (`graph.py`) — bipartite component–net graph.
5. **detect_rails** — net-name heuristics plus `voltage_source` to ground inference.
6. **enrich_component_roles** (`enrich/roles.py`) — lightweight role tags for reporting.
7. **detect_mvp_motifs** (`motifs/registry.py`) — staged detectors (op-amp structures first, then passives, switches, bridge).
8. **suppress_feedback_as_divider** (`dedup.py`) — remove false divider on op-amp feedback pair.
9. **enrich_block_parameters** (`params.py`) — sympy strings for key formulas.
10. **attach_mvp_calculations** (`bias.py`) — numeric engineering summaries.
11. **annotate_value_parse_features** (`confidence.py`) — value-parse evidence.
12. **apply_confidence_refinement** — evidence-weighted confidence + overlap handling.
13. **collect_warnings** (`warnings.py`) — motif and circuit-wide checks.
14. **segment_circuit** (`segmentation.py`) — connected-component coarse regions.
15. **infer_signal_path_hints** (`signal_flow.py`) — input-net naming BFS.
16. **apply_modernization_hints** (`modernization.py`) — rule-based suggestions.
17. **render_all_reports** (`reporting.py`) — engineering / concise / executive Markdown.

Optional LLM narration (`explain.optional_llm_narrate`) consumes **engineering** Markdown only as prompt scaffolding.

## Extension points

- New motifs: add detector under `motifs/`, register order in `motifs/registry.py`.
- Trust: extend `confidence.py` factors; add fields on `BlockDetection` in `models.py`.
- Product copy: add renderers in `reporting.py`; keep facts in structured models first.

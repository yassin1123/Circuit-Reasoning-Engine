"""Full analysis pipeline."""

from __future__ import annotations

from typing import Any

from circuit_reasoning.bias import attach_mvp_calculations
from circuit_reasoning.confidence import annotate_value_parse_features, apply_confidence_refinement
from circuit_reasoning.dedup import suppress_feedback_as_divider
from circuit_reasoning.enrich.roles import enrich_component_roles, roles_summary
from circuit_reasoning.graph import build_circuit_graph, detect_rails
from circuit_reasoning.modernization import apply_modernization_hints
from circuit_reasoning.models import CircuitDocument, ReasoningReport, report_to_json_dict
from circuit_reasoning.motifs.context import MotifContext
from circuit_reasoning.motifs.registry import detect_mvp_motifs
from circuit_reasoning.normalize import from_json_dict, normalize_input
from circuit_reasoning.params import enrich_block_parameters
from circuit_reasoning.reporting import render_all_reports
from circuit_reasoning.segmentation import segment_circuit
from circuit_reasoning.signal_flow import infer_signal_path_hints
from circuit_reasoning.validation import canonicalize_ground_nets, validate_document
from circuit_reasoning.viz import build_cytoscape_payload
from circuit_reasoning.warnings import collect_warnings


def _quality_scores(warnings: list, blocks: list) -> tuple[float, float, list[str]]:
    issues = {w.code for w in warnings}
    limiting: list[str] = []
    quality = 1.0
    completeness = 1.0
    if "insufficient_pins" in issues:
        quality -= 0.2
        completeness -= 0.18
        limiting.append("Some components have missing pin connectivity.")
    if "unknown_component_type" in issues:
        quality -= 0.12
        completeness -= 0.1
        limiting.append("Unknown component types reduce motif coverage.")
    if "unparsed_value" in issues or "missing_numeric_value" in issues:
        quality -= 0.1
        completeness -= 0.08
        limiting.append("Unparsed values limit numeric confidence and calculations.")
    if not blocks:
        completeness -= 0.22
        limiting.append("No functional motifs were confidently matched.")
    lowc = [b for b in blocks if b.confidence < 0.5]
    if lowc:
        completeness -= min(0.12, 0.03 * len(lowc))
        limiting.append("Several detected motifs remain low confidence.")
    quality = max(0.0, min(1.0, quality))
    completeness = max(0.0, min(1.0, completeness))
    return round(quality, 3), round(completeness, 3), limiting[:4]


class CircuitReasoningEngine:
    def analyze(self, data: dict[str, Any] | str | CircuitDocument, **kwargs) -> ReasoningReport:
        if isinstance(data, CircuitDocument):
            doc = data
        else:
            doc = normalize_input(data, ground_net=kwargs.get("ground_net"))

        doc = canonicalize_ground_nets(doc)
        val_ws = validate_document(doc)

        g = build_circuit_graph(doc)
        rails = detect_rails(doc, g)
        role_map = enrich_component_roles(doc, g, rails)

        ctx = MotifContext(doc=doc, graph=g, rails=rails)
        blocks = detect_mvp_motifs(ctx)
        blocks = suppress_feedback_as_divider(blocks)
        blocks = [enrich_block_parameters(b) for b in blocks]
        blocks = [attach_mvp_calculations(doc, rails, b) for b in blocks]
        annotate_value_parse_features(doc, blocks)
        blocks = apply_confidence_refinement(doc, g, rails, blocks)

        warnings = collect_warnings(doc, g, blocks)
        warnings.extend(val_ws)
        quality, completeness, limiting = _quality_scores(warnings, blocks)

        confs = [b.confidence for b in blocks]
        overall = round(sum(confs) / len(confs), 3) if confs else 0.0

        segments = segment_circuit(doc, g)
        sig = infer_signal_path_hints(doc, g)

        rep = ReasoningReport(
            circuit_title=doc.metadata.title,
            rails=rails,
            graph={**g.summary(), "component_roles": roles_summary(role_map)},
            blocks=blocks,
            warnings=warnings,
            segments=segments,
            signal_path_summary=sig,
            confidence=overall,
            input_quality_score=quality,
            analysis_completeness_score=completeness,
            limiting_factors=limiting,
            cytoscape=build_cytoscape_payload(doc, g, blocks),
        )
        apply_modernization_hints(rep)
        render_all_reports(rep)
        return rep


def analyze_circuit(data: dict[str, Any] | str | CircuitDocument, **kwargs) -> ReasoningReport:
    return CircuitReasoningEngine().analyze(data, **kwargs)


def analyze_from_dict(d: dict[str, Any], **kwargs) -> ReasoningReport:
    return analyze_circuit(from_json_dict(d), **kwargs)


__all__ = [
    "CircuitReasoningEngine",
    "analyze_circuit",
    "analyze_from_dict",
    "report_to_json_dict",
]

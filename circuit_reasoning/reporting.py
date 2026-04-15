"""Markdown and narrative export modes."""

from __future__ import annotations

from circuit_reasoning.models import ReasoningReport, Warning
from circuit_reasoning.signal_flow import summarize_for_report

# Short customer-facing phrasing for executive mode (codes not shown in prose).
_WARNING_EXECUTIVE_PHRASES: dict[str, str] = {
    "missing_flyback": "Inductive load switching may need a flyback or clamp path across the coil.",
    "high_gain": "Very high gain can amplify noise and stress bandwidth — review compensation.",
    "missing_numeric_value": "Some part values could not be read numerically; key calculations may be incomplete.",
    "unparsed_value": "A component value text was not understood; double-check ratings manually.",
    "decoupling_unverified": "Local supply decoupling near an active device was not obvious from the netlist.",
    "low_confidence_comparator": "A device looks comparator-like from topology alone — confirm device type and hysteresis.",
    "no_blocks_detected": "No standard functional blocks were recognized from the supplied connectivity.",
    "duplicate_component_id": "Duplicate reference designators can confuse analysis — use unique IDs.",
    "insufficient_pins": "A component is missing expected pin connections for reliable topology reasoning.",
    "orphan_net_in_list": "Some listed nets are not connected to any component pin.",
    "unknown_component_type": "An uncommon component type may limit motif coverage for that part.",
}


def _executive_warning_line(w: Warning) -> str:
    phrase = _WARNING_EXECUTIVE_PHRASES.get(w.code)
    if phrase:
        return phrase
    return w.message


def _top_risk_warnings(rep: ReasoningReport, limit: int = 5) -> list[Warning]:
    sev_rank = {"risk": 0, "warning": 1, "info": 2}
    return sorted(rep.warnings, key=lambda w: (sev_rank.get(w.severity, 3), w.code))[:limit]


def render_markdown_engineering(rep: ReasoningReport) -> str:
    """Full technical report: rails, graph, segments, signal hints, blocks, risks, modernization."""
    lines: list[str] = []
    if rep.circuit_title:
        lines.append(f"# {rep.circuit_title}")
        lines.append("")

    lines.append("## Circuit summary")
    lines.append(
        f"- **Blocks detected:** {len(rep.blocks)} | **Overall confidence:** {rep.confidence:.2f} | "
        f"**Warnings:** {len(rep.warnings)}"
    )
    lines.append(
        f"- **Input quality:** {rep.input_quality_score:.2f} | **Analysis completeness:** {rep.analysis_completeness_score:.2f}"
    )
    if rep.limiting_factors:
        lines.append(f"- **Limiting factors:** {'; '.join(rep.limiting_factors)}")
    lines.append("")

    lines.append("## Rails")
    r = rep.rails
    lines.append(f"- Ground: `{r.get('ground_net', '')}`")
    lines.append(f"- Positive: {', '.join(f'`{x}`' for x in r.get('positive_supply_nets', [])) or '(none)'}")
    lines.append(f"- Negative: {', '.join(f'`{x}`' for x in r.get('negative_supply_nets', [])) or '(none)'}")
    vsrc = r.get("voltage_sources") or []
    if vsrc:
        lines.append(f"- **DC sources:** {len(vsrc)} inferred rail connection(s) from `voltage_source` components.")
    lines.append("")

    lines.append("## Graph")
    g = rep.graph
    lines.append(f"- Components {g.get('num_components', 0)}, nets {g.get('num_nets', 0)}, edges {g.get('num_edges', 0)}")
    lines.append("")

    if rep.segments:
        lines.append("## Functional regions (segmentation)")
        for s in rep.segments:
            lines.append(f"- **{s.segment_id}** ({s.label}): {len(s.component_ids)} parts")
        lines.append("")

    if rep.signal_path_summary:
        lines.append("## Signal path (heuristic)")
        lines.append(summarize_for_report(rep.signal_path_summary))
        lines.append("")

    lines.append("## Functional blocks")
    if rep.blocks:
        for b in rep.blocks:
            lines.append(f"### `{b.block_type}` (confidence {b.confidence:.2f})")
            lines.append(f"- {b.human_summary}")
            if b.match_features:
                lines.append(f"- **Match:** {', '.join(b.match_features)}")
            if b.missing_features:
                lines.append(f"- **Missing:** {', '.join(b.missing_features)}")
            if b.alternative_interpretations:
                lines.append("- **Alternatives:**")
                for a in b.alternative_interpretations:
                    lines.append(f"  - {a}")
            if b.rejected_hypotheses:
                lines.append("- **Rejected / conflicts:**")
                for rh in b.rejected_hypotheses[:4]:
                    lines.append(f"  - {rh}")
            calc = b.parameters.get("calculations") or {}
            if calc:
                lines.append("- **Calculations:**")
                for k, v in calc.items():
                    lines.append(f"  - `{k}`: {v}")
            if b.confidence_factors:
                lines.append(f"- **Confidence factors:** {b.confidence_factors}")
            if b.evidence:
                lines.append(f"- Evidence: {'; '.join(b.evidence[:4])}")
            if b.assumptions:
                lines.append(f"- Assumptions: {'; '.join(b.assumptions[:3])}")
            if b.modernization_hints:
                lines.append("- **Modernization:**")
                for m in b.modernization_hints[:5]:
                    lines.append(f"  - {m}")
            lines.append("")
    else:
        lines.append("- No motifs matched with current rules and pin data.")
        lines.append("")

    lines.append("## Potential risks (warnings)")
    if rep.warnings:
        for w in rep.warnings:
            sug = f" Suggestion: {w.suggestion}" if w.suggestion else ""
            cf = f" (model conf={w.confidence:.2f})" if w.confidence is not None else ""
            lines.append(f"- **[{w.severity}]** `{w.code}`{cf}: {w.message}{sug}")
        lines.append("")
        lines.append("### Executive read (top risks)")
        for w in _top_risk_warnings(rep, 5):
            lines.append(f"- ({w.severity}) {_executive_warning_line(w)}")
    else:
        lines.append("- (none)")
    lines.append("")

    if rep.modernization_hints:
        lines.append("## Modernization opportunities (report-level)")
        for m in rep.modernization_hints[:12]:
            lines.append(f"- {m}")
        lines.append("")

    lines.append(f"## Confidence and trust\n\nMean block confidence after evidence weighting: **{rep.confidence:.2f}**.")
    return "\n".join(lines)


def render_markdown_concise(rep: ReasoningReport) -> str:
    """Short bullets for logs or CLI."""
    lines = [f"# {rep.circuit_title or 'Circuit'}", ""]
    lines.append(f"- Confidence: **{rep.confidence:.2f}** | Blocks: {len(rep.blocks)} | Warnings: {len(rep.warnings)}")
    lines.append(
        f"- Input quality: **{rep.input_quality_score:.2f}** | Analysis completeness: **{rep.analysis_completeness_score:.2f}**"
    )
    for b in rep.blocks[:8]:
        lines.append(f"- `{b.block_type}` ({b.confidence:.2f}): {b.human_summary}")
    if rep.warnings:
        lines.append("- Warnings: " + "; ".join(f"{w.code}" for w in rep.warnings[:6]))
    return "\n".join(lines)


def render_markdown_executive(rep: ReasoningReport) -> str:
    """Stakeholder-facing summary without deep evidence lists."""
    lines = [f"# Executive summary: {rep.circuit_title or 'Circuit analysis'}", ""]
    if not rep.blocks:
        lines.append("No strong functional motifs were identified from the supplied connectivity data.")
    else:
        lines.append("The analysis suggests the following functional elements:")
        for b in rep.blocks:
            lines.append(
                f"- **{b.block_type.replace('_', ' ').title()}** — {b.human_summary} (confidence {b.confidence:.0%})."
            )
    if rep.modernization_hints:
        lines.append("")
        lines.append("**Recommended follow-ups:**")
        for m in rep.modernization_hints[:5]:
            lines.append(f"- {m}")
    if rep.warnings:
        lines.append("")
        lines.append("**Risks and review items:**")
        for w in _top_risk_warnings(rep, 6):
            lines.append(f"- {_executive_warning_line(w)}")
    return "\n".join(lines)


def render_all_reports(rep: ReasoningReport) -> ReasoningReport:
    rep.markdown = render_markdown_engineering(rep)
    rep.markdown_concise = render_markdown_concise(rep)
    rep.markdown_executive = render_markdown_executive(rep)
    return rep

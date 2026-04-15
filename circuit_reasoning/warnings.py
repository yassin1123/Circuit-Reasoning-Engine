"""Deterministic warnings merged with validation issues."""

from __future__ import annotations

from circuit_reasoning.graph import CircuitGraph
from circuit_reasoning.models import BlockDetection, CircuitDocument, Warning
from circuit_reasoning.utils.values import parse_si_value


def collect_warnings(
    doc: CircuitDocument,
    g: CircuitGraph,
    blocks: list[BlockDetection],
) -> list[Warning]:
    out: list[Warning] = []

    if doc.components and not blocks:
        out.append(
            Warning(
                severity="info",
                code="no_blocks_detected",
                message="No motifs matched; check pin naming, component types, and that the graph is complete.",
                suggestion="Use explicit op-amp pin names (+, -, out) and two-terminal passives for best results.",
            )
        )

    for b in blocks:
        g_approx = b.parameters.get("gain_approx")
        if isinstance(g_approx, (int, float)) and abs(g_approx) > 200:
            out.append(
                Warning(
                    severity="warning",
                    code="high_gain",
                    message=f"Very high closed-loop gain (~{g_approx:.1f}) in {b.block_type} - noise and bandwidth may be problematic.",
                    related_components=b.component_ids,
                    confidence=0.75,
                    suggestion="Review compensation, bandwidth, and noise gain for the application.",
                )
            )
        if b.block_type == "transistor_switch" and not b.parameters.get("flyback_diode_seen"):
            out.append(
                Warning(
                    severity="warning",
                    code="missing_flyback",
                    message="Transistor switch without an observed flyback diode across the inductive load path.",
                    related_components=b.component_ids,
                    confidence=0.7,
                    suggestion="Place a reverse-biased diode across the coil or use a driver IC with integrated clamping.",
                )
            )
        if b.block_type == "comparator_like":
            out.append(
                Warning(
                    severity="info",
                    code="low_confidence_comparator",
                    message=f"{b.component_ids[0] if b.component_ids else '?'}: comparator-like classification is heuristic and often ambiguous.",
                    related_components=b.component_ids,
                    confidence=b.confidence,
                    suggestion="Verify device model (comparator vs op-amp) and add hysteresis if needed.",
                )
            )
        for cid in b.component_ids:
            comp = next((x for x in doc.components if x.id == cid), None)
            if not comp or not comp.value:
                continue
            if b.block_type in (
                "non_inverting_amplifier",
                "inverting_amplifier",
                "voltage_divider",
                "rc_low_pass",
                "rc_high_pass",
            ):
                kind = (
                    "resistance"
                    if comp.type.lower() == "resistor"
                    else "capacitance"
                    if comp.type.lower() == "capacitor"
                    else "generic"
                )
                if comp.type.lower() in ("resistor", "capacitor") and parse_si_value(comp.value, kind) is None:
                    out.append(
                        Warning(
                            severity="warning",
                            code="missing_numeric_value",
                            message=f"{cid}: value `{comp.value}` not parsed; calculations for `{b.block_type}` may be incomplete.",
                            related_components=[cid],
                            suggestion="Use SI-like strings (e.g. 10k, 100nF).",
                        )
                    )

    for c in doc.components:
        if c.type.lower() == "capacitor":
            v = parse_si_value(c.value, "generic")
            if c.value and v is None:
                out.append(
                    Warning(
                        severity="warning",
                        code="unparsed_value",
                        message=f"Could not parse capacitor value for {c.id} - check ratings manually.",
                        related_components=[c.id],
                        suggestion="Normalize value text (e.g. 100nF, 1uF).",
                    )
                )

    ic_ids = {x.id for x in doc.components if x.type.lower() in ("ic", "opamp")}
    cap_near: set[str] = set()
    for c in doc.components:
        if c.type.lower() != "capacitor":
            continue
        for p in c.pins:
            comps = g.components_sharing_net(p.node)
            if ic_ids & set(comps):
                cap_near.update(ic_ids & set(comps))

    for oid in sorted(ic_ids - cap_near):
        out.append(
            Warning(
                severity="info",
                code="decoupling_unverified",
                message=f"{oid}: no capacitor found sharing a net with this IC - verify local decoupling layout.",
                related_components=[oid],
                suggestion="Add 100nF ceramic (typical) from each supply pin group to ground return.",
            )
        )

    return out

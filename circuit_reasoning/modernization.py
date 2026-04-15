"""Rule-based modernization hints (no LLM)."""

from __future__ import annotations

from circuit_reasoning.models import BlockDetection, ReasoningReport, Warning


def hints_for_block(block: BlockDetection) -> list[str]:
    h: list[str] = []
    t = block.block_type
    if t == "transistor_switch":
        h.append("Consider a logic-level MOSFET if switching loss or drive current is a concern.")
        if not block.parameters.get("flyback_diode_seen"):
            h.append("Add a flyback diode across inductive loads driven from this node.")
    if t == "relay_driver":
        h.append("Verify diode ratings against coil energy and supply voltage.")
    if t in ("non_inverting_amplifier", "inverting_amplifier"):
        g = block.parameters.get("gain_approx")
        if isinstance(g, (int, float)) and abs(g) > 50:
            h.append("High gain: consider bandwidth, noise gain, and stability compensation.")
        h.append("Validate op-amp choice for supply headroom and input common-mode range.")
    if t == "comparator_like":
        h.append("Add explicit hysteresis or verify open-collector output style if driving logic.")
    if t == "bridge_rectifier":
        h.append("Add bulk capacitance and inrush/fuse strategy appropriate to load current.")
    return h


def report_level_hints(warnings: list[Warning]) -> list[str]:
    out: list[str] = []
    codes = {w.code for w in warnings}
    if "decoupling_unverified" in codes:
        out.append("Add or verify local decoupling capacitors at each active IC supply pin group.")
    if "unparsed_value" in codes:
        out.append("Normalize component values in the source netlist for automated rating checks.")
    return out


def apply_modernization_hints(report: ReasoningReport) -> None:
    all_h: list[str] = []
    for b in report.blocks:
        bh = hints_for_block(b)
        b.modernization_hints.extend(bh)
        all_h.extend(bh)
    all_h.extend(report_level_hints(report.warnings))
    # de-dupe preserve order
    seen: set[str] = set()
    uniq = []
    for x in all_h:
        if x not in seen:
            seen.add(x)
            uniq.append(x)
    report.modernization_hints = uniq

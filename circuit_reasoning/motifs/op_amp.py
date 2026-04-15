"""Op-amp topology motifs."""

from __future__ import annotations

from circuit_reasoning.models import BlockDetection
from circuit_reasoning.motifs.context import MotifContext
from circuit_reasoning.utils.values import parse_si_value


def _opamp_pins(c):
    """Return dict with keys '+', '-', 'out' if discoverable."""
    if len(c.pins) < 3:
        return None, []
    by_name: dict[str, str] = {}
    for p in c.pins:
        n = (p.name or "").strip().lower()
        if n in ("+", "in+", "noninv", "vip", "vp"):
            by_name["+"] = p.node
        elif n in ("-", "in-", "inv", "vim", "vm"):
            by_name["-"] = p.node
        elif n in ("out", "vo", "vout"):
            by_name["out"] = p.node
    feats: list[str] = []
    if len(by_name) == 3:
        feats.append("explicit_opamp_pins")
        return {k: by_name[k] for k in ("+", "-", "out")}, feats
    if len(c.pins) == 3:
        feats.append("inferred_pin_order")
        return {"+": c.pins[0].node, "-": c.pins[1].node, "out": c.pins[2].node}, feats
    return None, []


def _find_r_between(ctx: MotifContext, a: str, b: str) -> list:
    out = []
    for c in ctx.doc.components:
        if c.type.lower() != "resistor" or len(c.pins) != 2:
            continue
        u, v = c.pins[0].node, c.pins[1].node
        if {u, v} == {a, b}:
            out.append(c)
    return out


def _tie_to_ground(ctx: MotifContext, net: str) -> bool:
    return net.lower() == ctx.doc.ground_net.lower()


def detect_voltage_follower(ctx: MotifContext) -> list[BlockDetection]:
    out: list[BlockDetection] = []
    for u in ctx.doc.components:
        if u.type.lower() not in ("opamp", "ic"):
            continue
        pmap, feats = _opamp_pins(u)
        if not pmap:
            continue
        ninv, inv, oot = pmap["+"], pmap["-"], pmap["out"]
        if inv != oot:
            continue
        out.append(
            BlockDetection(
                block_type="voltage_follower",
                confidence=0.91,
                component_ids=[u.id],
                net_names=[ninv, inv, oot],
                evidence=[f"{u.id} output tied to inverting input (unity-gain buffer)."],
                assumptions=["Ideal op-amp."],
                parameters={"opamp": u.id, "gain_approx": 1.0},
                human_summary=f"Voltage follower (buffer) using {u.id}.",
                match_features=feats + ["unity_gain_feedback"],
            )
        )
    return out


def detect_non_inverting_amp(ctx: MotifContext) -> list[BlockDetection]:
    out: list[BlockDetection] = []
    for u in ctx.doc.components:
        if u.type.lower() not in ("opamp", "ic"):
            continue
        pmap, feats = _opamp_pins(u)
        if not pmap:
            continue
        ninv, inv, oot = pmap["+"], pmap["-"], pmap["out"]
        if inv == oot:
            continue
        if _tie_to_ground(ctx, ninv):
            continue
        rf_list = _find_r_between(ctx, oot, inv)
        rg_list = _find_r_between(ctx, inv, ctx.doc.ground_net)
        if not rf_list or not rg_list:
            continue
        rf, rg = rf_list[0], rg_list[0]
        rvf = parse_si_value(rf.value, "resistance")
        rvg = parse_si_value(rg.value, "resistance")
        gain = None
        if rvf and rvg:
            gain = 1.0 + rvf / rvg
        params: dict = {"opamp": u.id, "Rf": rf.id, "Rg": rg.id, "gain_approx": round(gain, 4) if gain else None}
        summ = f"Non-inverting amplifier around {u.id}"
        if gain:
            summ += f", gain ~ {gain:.3f}"
        out.append(
            BlockDetection(
                block_type="non_inverting_amplifier",
                confidence=0.9,
                component_ids=[u.id, rf.id, rg.id],
                net_names=[ninv, inv, oot],
                evidence=[
                    f"{rf.id} feedback from output to inverting input",
                    f"{rg.id} from inverting input to ground",
                    f"signal at non-inverting input network {ninv}",
                ],
                assumptions=["Ideal op-amp, neglect loading."],
                parameters=params,
                human_summary=summ,
                match_features=feats + ["feedback_R_to_negative_input", "R_to_ground_from_negative_input"],
            )
        )
    return out


def detect_inverting_amp(ctx: MotifContext) -> list[BlockDetection]:
    out: list[BlockDetection] = []
    for u in ctx.doc.components:
        if u.type.lower() not in ("opamp", "ic"):
            continue
        pmap, feats = _opamp_pins(u)
        if not pmap:
            continue
        ninv, inv, oot = pmap["+"], pmap["-"], pmap["out"]
        if not _tie_to_ground(ctx, ninv):
            continue
        rf_list = _find_r_between(ctx, oot, inv)
        if not rf_list:
            continue
        rf = rf_list[0]
        r_in = None
        sig = None
        for r in ctx.doc.components:
            if r.type.lower() != "resistor" or len(r.pins) != 2 or r.id == rf.id:
                continue
            a, b = r.pins[0].node, r.pins[1].node
            if inv in (a, b) and ctx.doc.ground_net not in (a, b):
                r_in = r
                sig = b if a == inv else a
                break
        if not r_in or sig is None:
            continue
        rvf = parse_si_value(rf.value, "resistance")
        rvi = parse_si_value(r_in.value, "resistance")
        gain = None
        if rvf and rvi:
            gain = -(rvf / rvi)
        params = {
            "opamp": u.id,
            "Rf": rf.id,
            "Rin": r_in.id,
            "gain_approx": round(gain, 4) if gain else None,
            "input_net": sig,
        }
        summ = f"Inverting amplifier around {u.id}"
        if gain:
            summ += f", gain ~ {gain:.3f}"
        out.append(
            BlockDetection(
                block_type="inverting_amplifier",
                confidence=0.85,
                component_ids=[u.id, rf.id, r_in.id],
                net_names=[sig, inv, oot],
                evidence=[
                    f"{r_in.id} feeds inverting input",
                    f"{rf.id} feedback output to inverting input",
                    f"non-inverting input at reference ({ninv})",
                ],
                assumptions=["Ideal op-amp."],
                parameters=params,
                human_summary=summ,
                match_features=feats + ["feedback_R_to_negative_input", "reference_on_positive_input"],
            )
        )
    return out


def detect_comparator_like(ctx: MotifContext) -> list[BlockDetection]:
    """Heuristic: op-amp without classic linear feedback from output to inverting input."""
    out: list[BlockDetection] = []
    for u in ctx.doc.components:
        if u.type.lower() not in ("opamp", "ic"):
            continue
        pmap, feats = _opamp_pins(u)
        if not pmap:
            continue
        ninv, inv, oot = pmap["+"], pmap["-"], pmap["out"]
        if _tie_to_ground(ctx, ninv) or _tie_to_ground(ctx, inv):
            continue
        if _find_r_between(ctx, oot, inv):
            continue
        rejected: list[str] = []
        for cap in ctx.doc.components:
            if cap.type.lower() != "capacitor" or len(cap.pins) != 2:
                continue
            ca, cb = cap.pins[0].node, cap.pins[1].node
            if {ca, cb} == {inv, oot}:
                rejected.append(
                    "Capacitor between output and inverting input often indicates a compensated linear amplifier, not a bare comparator."
                )
                break
        out.append(
            BlockDetection(
                block_type="comparator_like",
                confidence=0.52,
                component_ids=[u.id],
                net_names=[ninv, inv, oot],
                evidence=[
                    f"{u.id}: both inputs off ground and no resistor feedback from output to inverting input.",
                ],
                assumptions=["May be unused section, model, or different topology."],
                parameters={"opamp": u.id},
                human_summary=f"Possible comparator or open-loop use of {u.id} (low confidence).",
                match_features=feats + ["no_R_feedback_output_to_inv"],
                alternative_interpretations=[
                    "Could be mis-annotated op-amp, tri-state buffer symbol, or incomplete extraction.",
                ],
                rejected_hypotheses=rejected,
            )
        )
    return out

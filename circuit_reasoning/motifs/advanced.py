"""Extended analog/power motifs for deeper real-world coverage."""

from __future__ import annotations

from circuit_reasoning.models import BlockDetection
from circuit_reasoning.motifs.context import MotifContext
from circuit_reasoning.motifs.op_amp import _opamp_pins
from circuit_reasoning.utils.values import parse_si_value


def _gnd(ctx: MotifContext, net: str) -> bool:
    return net.lower() == ctx.doc.ground_net.lower()


def _bjt_pinmap(c) -> dict[str, str] | None:
    m: dict[str, str] = {}
    for p in c.pins:
        n = (p.name or "").strip().lower()
        if n in ("b", "base"):
            m["b"] = p.node
        elif n in ("c", "collector"):
            m["c"] = p.node
        elif n in ("e", "emitter"):
            m["e"] = p.node
    if len(m) == 3:
        return m
    if len(c.pins) == 3:
        return {"c": c.pins[0].node, "b": c.pins[1].node, "e": c.pins[2].node}
    return None


def _mosfet_pinmap(c) -> dict[str, str] | None:
    m: dict[str, str] = {}
    for p in c.pins:
        n = (p.name or "").strip().lower()
        if n in ("g", "gate"):
            m["g"] = p.node
        elif n in ("d", "drain"):
            m["d"] = p.node
        elif n in ("s", "source"):
            m["s"] = p.node
    if len(m) == 3:
        return m
    if len(c.pins) == 3:
        return {"d": c.pins[0].node, "g": c.pins[1].node, "s": c.pins[2].node}
    return None


def _resistors_on_net(ctx: MotifContext, net: str) -> list:
    out = []
    for r in ctx.doc.components:
        if r.type.lower() != "resistor" or len(r.pins) != 2:
            continue
        if net in (r.pins[0].node, r.pins[1].node):
            out.append(r)
    return out


def detect_emitter_follower(ctx: MotifContext) -> list[BlockDetection]:
    out: list[BlockDetection] = []
    for q in ctx.doc.components:
        if q.type.lower() != "bjt":
            continue
        pm = _bjt_pinmap(q)
        if not pm:
            continue
        base, coll, emit = pm["b"], pm["c"], pm["e"]
        if _gnd(ctx, emit):
            continue
        pos = set((ctx.rails or {}).get("positive_supply_nets") or [])
        if coll not in pos and not coll.upper().startswith("V"):
            continue
        if any(
            r.type.lower() == "resistor"
            and len(r.pins) == 2
            and coll in (r.pins[0].node, r.pins[1].node)
            for r in ctx.doc.components
        ):
            continue
        out.append(
            BlockDetection(
                block_type="emitter_follower",
                confidence=0.77,
                component_ids=[q.id],
                net_names=[base, coll, emit],
                evidence=[
                    f"{q.id} collector tied to likely rail `{coll}`",
                    f"{q.id} output likely taken from emitter `{emit}`",
                ],
                assumptions=["Assumes NPN-style follower topology from pin naming and rail context."],
                parameters={"transistor": q.id, "base_net": base, "collector_net": coll, "emitter_net": emit},
                human_summary=f"Emitter follower candidate around {q.id}.",
                match_features=["collector_on_supply", "emitter_output_candidate"],
            )
        )
    return out


def detect_common_emitter_amplifier(ctx: MotifContext) -> list[BlockDetection]:
    out: list[BlockDetection] = []
    for q in ctx.doc.components:
        if q.type.lower() != "bjt":
            continue
        pm = _bjt_pinmap(q)
        if not pm:
            continue
        base, coll, emit = pm["b"], pm["c"], pm["e"]
        if _gnd(ctx, emit):
            continue
        re = next(
            (
                r
                for r in _resistors_on_net(ctx, emit)
                if _gnd(ctx, r.pins[0].node) or _gnd(ctx, r.pins[1].node)
            ),
            None,
        )
        rc = next((r for r in _resistors_on_net(ctx, coll) if r.id != (re.id if re else "")), None)
        if not (re and rc):
            continue
        out.append(
            BlockDetection(
                block_type="common_emitter_amplifier",
                confidence=0.73,
                component_ids=[q.id, rc.id, re.id],
                net_names=[base, coll, emit],
                evidence=[
                    f"Collector `{coll}` loaded by resistor {rc.id}",
                    f"Emitter `{emit}` has degeneration resistor {re.id} to ground",
                ],
                assumptions=["Base network is assumed to be a small-signal drive/bias source."],
                parameters={"transistor": q.id, "collector_resistor": rc.id, "emitter_resistor": re.id},
                human_summary=f"Common-emitter gain stage candidate using {q.id}.",
                match_features=["collector_load_resistor", "emitter_degeneration"],
                alternative_interpretations=[
                    "Could be a current sink/sense stage if collector is tied into a control loop."
                ],
            )
        )
    return out


def detect_ac_coupling_capacitor(ctx: MotifContext) -> list[BlockDetection]:
    out: list[BlockDetection] = []
    for c in ctx.doc.components:
        if c.type.lower() != "capacitor" or len(c.pins) != 2:
            continue
        a, b = c.pins[0].node, c.pins[1].node
        if _gnd(ctx, a) or _gnd(ctx, b):
            continue
        ra = [r for r in _resistors_on_net(ctx, a) if _gnd(ctx, r.pins[0].node) or _gnd(ctx, r.pins[1].node)]
        rb = [r for r in _resistors_on_net(ctx, b) if _gnd(ctx, r.pins[0].node) or _gnd(ctx, r.pins[1].node)]
        if not (ra or rb):
            continue
        out.append(
            BlockDetection(
                block_type="ac_coupling_capacitor",
                confidence=0.7,
                component_ids=[c.id] + [x.id for x in (ra[:1] + rb[:1])],
                net_names=[a, b],
                evidence=[
                    f"{c.id} is series between non-ground nets `{a}` and `{b}`",
                    "At least one side has resistive bias to ground (high-pass style coupling).",
                ],
                assumptions=["Signal source/load impedances are inferred from passive context only."],
                parameters={"capacitor": c.id, "left_net": a, "right_net": b},
                human_summary=f"AC-coupling capacitor candidate: {c.id}.",
                match_features=["series_cap_between_signal_domains", "bias_resistor_seen"],
            )
        )
    return out


def detect_linear_regulator_stage(ctx: MotifContext) -> list[BlockDetection]:
    out: list[BlockDetection] = []
    for u in ctx.doc.components:
        ul = u.type.lower()
        if ul not in ("regulator", "linear_regulator", "ic"):
            continue
        if len(u.pins) < 3:
            continue
        by_name = {(p.name or "").strip().lower(): p.node for p in u.pins}
        in_net = by_name.get("in") or by_name.get("vin")
        out_net = by_name.get("out") or by_name.get("vout")
        gnd = by_name.get("gnd") or by_name.get("ground")
        if not (in_net and out_net and gnd):
            continue
        if not _gnd(ctx, gnd):
            continue
        out.append(
            BlockDetection(
                block_type="linear_regulator_stage",
                confidence=0.79,
                component_ids=[u.id],
                net_names=[in_net, out_net, gnd],
                evidence=[f"{u.id} has explicit IN/OUT/GND pins."],
                assumptions=["Device function inferred from pin naming and type tag."],
                parameters={"regulator": u.id, "vin_net": in_net, "vout_net": out_net},
                human_summary=f"Linear regulator stage around {u.id}.",
                match_features=["explicit_regulator_pin_roles"],
            )
        )
    return out


def detect_low_side_nmos_switch(ctx: MotifContext) -> list[BlockDetection]:
    out: list[BlockDetection] = []
    for m in ctx.doc.components:
        if m.type.lower() != "mosfet":
            continue
        pm = _mosfet_pinmap(m)
        if not pm:
            continue
        d, g, s = pm["d"], pm["g"], pm["s"]
        if not _gnd(ctx, s):
            continue
        rg = next((r for r in _resistors_on_net(ctx, g)), None)
        out.append(
            BlockDetection(
                block_type="low_side_nmos_switch",
                confidence=0.76,
                component_ids=[m.id] + ([rg.id] if rg else []),
                net_names=[d, g, s],
                evidence=[f"{m.id} source at ground and drain on switched net `{d}`."],
                assumptions=["MOSFET channel type is inferred as NMOS from low-side placement."],
                parameters={"mosfet": m.id, "drain_net": d, "gate_net": g, "source_net": s},
                human_summary=f"Low-side NMOS switch candidate ({m.id}).",
                match_features=["mosfet_source_at_return", "switched_drain_node"],
                alternative_interpretations=["May also be part of level-shift or clamp topology without full gate-drive context."],
            )
        )
    return out


def detect_comparator_with_hysteresis(ctx: MotifContext) -> list[BlockDetection]:
    out: list[BlockDetection] = []
    for u in ctx.doc.components:
        if u.type.lower() not in ("opamp", "ic"):
            continue
        pmap, feats = _opamp_pins(u)
        if not pmap:
            continue
        ninv, inv, oot = pmap["+"], pmap["-"], pmap["out"]
        if _gnd(ctx, ninv) or _gnd(ctx, inv):
            continue
        if not any(r.type.lower() == "resistor" and len(r.pins) == 2 and oot in (r.pins[0].node, r.pins[1].node) and ninv in (r.pins[0].node, r.pins[1].node) for r in ctx.doc.components):
            continue
        out.append(
            BlockDetection(
                block_type="comparator_with_hysteresis",
                confidence=0.74,
                component_ids=[u.id],
                net_names=[ninv, inv, oot],
                evidence=[f"{u.id} has output-fed resistor to non-inverting input (positive feedback)."],
                assumptions=["Comparator behavior inferred from positive feedback and open-loop style inputing."],
                parameters={"opamp": u.id},
                human_summary=f"Comparator with hysteresis candidate around {u.id}.",
                match_features=feats + ["positive_feedback_to_noninv"],
            )
        )
    return out


def detect_active_low_pass(ctx: MotifContext) -> list[BlockDetection]:
    out: list[BlockDetection] = []
    for u in ctx.doc.components:
        if u.type.lower() not in ("opamp", "ic"):
            continue
        pmap, feats = _opamp_pins(u)
        if not pmap:
            continue
        inv, oot = pmap["-"], pmap["out"]
        rf = next(
            (
                r
                for r in ctx.doc.components
                if r.type.lower() == "resistor"
                and len(r.pins) == 2
                and {r.pins[0].node, r.pins[1].node} == {inv, oot}
            ),
            None,
        )
        cf = next(
            (
                c
                for c in ctx.doc.components
                if c.type.lower() == "capacitor"
                and len(c.pins) == 2
                and {c.pins[0].node, c.pins[1].node} == {inv, oot}
            ),
            None,
        )
        if not (rf and cf):
            continue
        rv = parse_si_value(rf.value, "resistance")
        cv = parse_si_value(cf.value, "capacitance")
        fc = None
        if rv and cv:
            fc = 1.0 / (2.0 * 3.141592653589793 * rv * cv)
        params = {"opamp": u.id, "feedback_resistor": rf.id, "feedback_capacitor": cf.id}
        if fc:
            params["fc_hz_approx"] = round(fc, 3)
        out.append(
            BlockDetection(
                block_type="active_low_pass",
                confidence=0.72,
                component_ids=[u.id, rf.id, cf.id],
                net_names=[inv, oot],
                evidence=[f"{rf.id} and {cf.id} both connect output to inverting input."],
                assumptions=["Simplified single-pole active LPF heuristic."],
                parameters=params,
                human_summary=f"Active low-pass stage around {u.id}.",
                match_features=feats + ["parallel_R_C_feedback"],
            )
        )
    return out


def detect_zener_clamp(ctx: MotifContext) -> list[BlockDetection]:
    out: list[BlockDetection] = []
    for z in ctx.doc.components:
        if z.type.lower() not in ("zener", "tvs") or len(z.pins) != 2:
            continue
        a, b = z.pins[0].node, z.pins[1].node
        if _gnd(ctx, a) ^ _gnd(ctx, b):
            net = b if _gnd(ctx, a) else a
            out.append(
                BlockDetection(
                    block_type="zener_clamp",
                    confidence=0.71,
                    component_ids=[z.id],
                    net_names=[net, ctx.doc.ground_net],
                    evidence=[f"{z.id} is a zener/TVS-style part from `{net}` to ground."],
                    assumptions=["Polarity and transient rating are not validated from netlist alone."],
                    parameters={"clamp_device": z.id, "clamped_net": net},
                    human_summary=f"Zener/TVS clamp candidate on `{net}`.",
                    match_features=["zener_or_tvs_shunt_to_ground"],
                )
            )
    return out

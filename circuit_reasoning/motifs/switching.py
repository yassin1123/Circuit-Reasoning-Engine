"""Transistor switch motif (MVP: low-side NPN)."""

from __future__ import annotations

from circuit_reasoning.graph import infer_rail_nets
from circuit_reasoning.models import BlockDetection
from circuit_reasoning.motifs.context import MotifContext


def _base_bias_divider(ctx: MotifContext, base_node: str) -> bool:
    """True if two resistors tie base to a positive-ish net and to return (bias divider sketch)."""
    gnd = ctx.doc.ground_net.lower()
    pos = set((ctx.rails or {}).get("positive_supply_nets") or [])
    seen_hi = seen_lo = False
    for r in ctx.doc.components:
        if r.type.lower() != "resistor" or len(r.pins) != 2:
            continue
        u, v = r.pins[0].node, r.pins[1].node
        if base_node not in (u, v):
            continue
        other = v if u == base_node else u
        ol = other.lower()
        if ol == gnd or ol in ("gnd", "agnd", "dgnd", "0"):
            seen_lo = True
        elif other in pos or other.upper().startswith("V"):
            seen_hi = True
    return seen_hi and seen_lo


def _drive_net_gpio_like(drive_net: str | None) -> bool:
    if not drive_net:
        return False
    d = drive_net.upper()
    return any(x in d for x in ("GPIO", "MCU", "CPU", "DIG", "CTRL", "EN", "PWM", "PORT"))


def _bjt_pins(c):
    m: dict[str, str] = {}
    for p in c.pins:
        n = (p.name or "").lower()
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


def detect_transistor_switch(ctx: MotifContext) -> list[BlockDetection]:
    """NPN low-side: emitter to ground, collector to load net, base via series resistor."""
    out: list[BlockDetection] = []
    rails = infer_rail_nets(ctx.graph)
    gnd = ctx.doc.ground_net

    for q in ctx.doc.components:
        if q.type.lower() != "bjt":
            continue
        pm = _bjt_pins(q)
        if not pm:
            continue
        ce, bb, ee = pm["c"], pm["b"], pm["e"]
        if ee.lower() != gnd.lower():
            continue
        rb = None
        for r in ctx.doc.components:
            if r.type.lower() != "resistor" or len(r.pins) != 2:
                continue
            a, b = r.pins[0].node, r.pins[1].node
            if bb in (a, b) and {a, b} != {ce, ee}:
                rb = r
                break
        if not rb:
            continue
        a, b = rb.pins[0].node, rb.pins[1].node
        if bb == a:
            drive_net = b
        elif bb == b:
            drive_net = a
        else:
            drive_net = None
        flyback = False
        for d in ctx.doc.components:
            if d.type.lower() != "diode" or len(d.pins) != 2:
                continue
            da, db = d.pins[0].node, d.pins[1].node
            if {da, db} == {ce, ee} or (ce in (da, db) and (da in rails or db in rails)):
                flyback = True
                break
        conf = 0.78 if flyback else 0.72
        alts: list[str] = []
        if _base_bias_divider(ctx, bb):
            alts.append(
                "Base bias resembles a resistor divider to rails — could be a small-signal common-emitter stage rather than a saturated GPIO switch."
            )
            conf = max(0.56, conf - 0.12)
        if _drive_net_gpio_like(drive_net):
            conf = min(0.92, conf + 0.06)
        summ = f"Transistor switch ({q.id}): emitter at ground, base via {rb.id}."
        if not flyback:
            summ += " No flyback diode observed on collector/emitter path."
        btype = "relay_driver" if flyback else "transistor_switch"
        if flyback:
            summ = f"Relay/inductive driver pattern ({q.id}) with observed flyback path."
        out.append(
            BlockDetection(
                block_type=btype,
                confidence=conf,
                component_ids=[q.id, rb.id],
                net_names=[ce, bb, ee],
                evidence=[
                    f"{q.id} emitter at {ee}",
                    f"base drive through {rb.id}",
                    f"collector on {ce}",
                ],
                assumptions=["NPN assumed from pin naming."],
                parameters={
                    "collector_net": ce,
                    "base_net": bb,
                    "base_resistor": rb.id,
                    "base_drive_net": drive_net,
                    "flyback_diode_seen": flyback,
                },
                human_summary=summ,
                match_features=["npn_emitter_at_return", "base_series_resistor"],
                alternative_interpretations=alts,
            )
        )
    return out

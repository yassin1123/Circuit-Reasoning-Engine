"""Passive motifs: divider, RC filters, decoupling hints."""

from __future__ import annotations

import re

from circuit_reasoning.models import BlockDetection
from circuit_reasoning.motifs.context import MotifContext
from circuit_reasoning.utils.values import parse_si_value, rc_cutoff_hz


def _gnd(ctx: MotifContext, net: str) -> bool:
    return net.lower() == ctx.doc.ground_net.lower()


def _ends_share_tap(
    a1: str, b1: str, a2: str, b2: str
) -> tuple[str, str, str] | None:
    """If two two-terminal parts share exactly one net (tap), return (end1, tap, end2)."""
    pairs = [(a1, b1, a2, b2), (a1, b1, b2, a2)]
    for x, y, u, v in pairs:
        if x == u and x not in (y, v):
            return y, x, v
        if x == v and x not in (y, u):
            return y, x, u
        if y == u and y not in (x, v):
            return x, y, v
        if y == v and y not in (x, u):
            return x, y, u
    return None


def detect_voltage_dividers(ctx: MotifContext) -> list[BlockDetection]:
    out: list[BlockDetection] = []
    resistors = [c for c in ctx.doc.components if c.type.lower() == "resistor"]
    seen: set[frozenset[str]] = set()

    for i, r1 in enumerate(resistors):
        if len(r1.pins) != 2:
            continue
        n1a, n1b = r1.pins[0].node, r1.pins[1].node
        for r2 in resistors[i + 1 :]:
            if len(r2.pins) != 2:
                continue
            n2a, n2b = r2.pins[0].node, r2.pins[1].node
            trip = _ends_share_tap(n1a, n1b, n2a, n2b)
            if trip is None:
                continue
            high_side, tap, low_side = trip
            nets4 = {n1a, n1b, n2a, n2b}
            if len(nets4) < 3:
                continue
            gnds = [n for n in (high_side, low_side) if _gnd(ctx, n)]
            if len(gnds) != 1:
                continue
            low = gnds[0]
            high = low_side if high_side == low else high_side
            if _gnd(ctx, high):
                continue

            key = frozenset({r1.id, r2.id})
            if key in seen:
                continue
            seen.add(key)

            r1_nets = {n1a, n1b}
            r_high, r_low = None, None
            if tap in r1_nets:
                other = n1b if n1a == tap else n1a
                if other == high:
                    r_high = r1.id
                elif other == low:
                    r_low = r1.id
            if tap in {n2a, n2b}:
                other = n2b if n2a == tap else n2a
                if other == high:
                    r_high = r2.id
                elif other == low:
                    r_low = r2.id

            def _rv(cid: str | None) -> float | None:
                if not cid:
                    return None
                cc = ctx.comp(cid)
                return parse_si_value(cc.value if cc else None, "resistance") if cc else None

            ru, rl = _rv(r_high), _rv(r_low)

            params: dict = {"tap_net": tap, "high_net": high, "low_net": low}
            if ru and rl:
                params["vout_over_vin_approx"] = round(rl / (ru + rl), 4)
            params["r_upper_id"] = r_high
            params["r_lower_id"] = r_low

            out.append(
                BlockDetection(
                    block_type="voltage_divider",
                    confidence=0.88,
                    component_ids=[r1.id, r2.id],
                    net_names=[high, tap, low],
                    evidence=[
                        f"series resistors {r1.id} and {r2.id} share tap {tap}",
                        f"stack from {high} to {low} (ground)",
                    ],
                    assumptions=[],
                    parameters=params,
                    human_summary=f"Resistive divider: output at {tap} from {high} to ground.",
                    match_features=["two_resistors_common_tap_to_ground"],
                )
            )
    return out


def detect_rc_lowpass(ctx: MotifContext) -> list[BlockDetection]:
    """R from input to node, C from node to ground."""
    out: list[BlockDetection] = []
    pos = set((ctx.rails or {}).get("positive_supply_nets") or [])
    rs = [c for c in ctx.doc.components if c.type.lower() == "resistor"]
    cs = [c for c in ctx.doc.components if c.type.lower() == "capacitor"]

    for r in rs:
        if len(r.pins) != 2:
            continue
        ra, rb = r.pins[0].node, r.pins[1].node
        for c in cs:
            if len(c.pins) != 2:
                continue
            ca, cb = c.pins[0].node, c.pins[1].node
            if _gnd(ctx, ca) and not _gnd(ctx, cb):
                mid, gndn = cb, ca
            elif _gnd(ctx, cb) and not _gnd(ctx, ca):
                mid, gndn = ca, cb
            else:
                continue
            if mid not in (ra, rb):
                continue
            other_r = rb if mid == ra else ra
            if _gnd(ctx, other_r):
                continue
            rv = parse_si_value(r.value, "resistance")
            cv = parse_si_value(c.value, "capacitance")
            if mid in pos and cv is not None and cv >= 10e-6:
                continue
            fc = rc_cutoff_hz(rv, cv) if rv and cv else None
            params: dict = {"r": r.id, "c": c.id, "input_net": other_r, "output_net": mid}
            if fc:
                params["fc_hz"] = round(fc, 3)
            summ = f"First-order RC low-pass: R={r.id}, C={c.id}"
            if fc:
                summ += f", fc ~ {fc:.2f} Hz"
            alts: list[str] = []
            if mid in pos or other_r in pos:
                alts.append(
                    "Topology matches RC low-pass, but a rail-adjacent node may instead be supply filtering or loading; treat as signal LPF only if the series path is the intended signal chain."
                )
            if _net_touches_opamp_signal_input(ctx, other_r) or _net_touches_opamp_signal_input(ctx, mid):
                alts.append(
                    "Node neighbors an op-amp input path — more consistent with intentional signal filtering than bulk decoupling alone."
                )
            conf = 0.78 if (mid in pos or other_r in pos) and not _net_touches_opamp_signal_input(ctx, mid) else 0.84
            out.append(
                BlockDetection(
                    block_type="rc_low_pass",
                    confidence=conf,
                    component_ids=[r.id, c.id],
                    net_names=[other_r, mid, ctx.doc.ground_net],
                    evidence=[
                        f"{r.id} connects {other_r} to {mid}",
                        f"{c.id} shunts {mid} to ground",
                    ],
                    assumptions=["Source/load impedances not modeled."],
                    parameters=params,
                    human_summary=summ,
                    match_features=["topology_series_R_shunt_C_to_ground"],
                    alternative_interpretations=alts,
                )
            )
    return out


def _net_touches_opamp_signal_input(ctx: MotifContext, net: str) -> bool:
    """True if net is non-inverting input (+) of an op-amp (heuristic for signal vs decoupling)."""
    for u in ctx.doc.components:
        if u.type.lower() not in ("opamp", "ic"):
            continue
        for p in u.pins:
            n = (p.name or "").strip().lower()
            if n in ("+", "in+", "noninv", "vip", "vp") and p.node == net:
                return True
    return False


def detect_rc_highpass(ctx: MotifContext) -> list[BlockDetection]:
    """C in series between input and node, R from node to ground."""
    out: list[BlockDetection] = []
    rs = [c for c in ctx.doc.components if c.type.lower() == "resistor"]
    cs = [c for c in ctx.doc.components if c.type.lower() == "capacitor"]

    for c in cs:
        if len(c.pins) != 2:
            continue
        ca, cb = c.pins[0].node, c.pins[1].node
        for r in rs:
            if len(r.pins) != 2:
                continue
            ra, rb = r.pins[0].node, r.pins[1].node
            for mid in (ca, cb):
                other_c = cb if mid == ca else ca
                if _gnd(ctx, other_c) or _gnd(ctx, mid):
                    continue
                if mid not in (ra, rb):
                    continue
                r_other = rb if mid == ra else ra
                if not _gnd(ctx, r_other):
                    continue
                rv = parse_si_value(r.value, "resistance")
                cv = parse_si_value(c.value, "capacitance")
                fc = rc_cutoff_hz(rv, cv) if rv and cv else None
                params: dict = {"r": r.id, "c": c.id, "input_net": other_c, "output_net": mid}
                if fc:
                    params["fc_hz"] = round(fc, 3)
                summ = f"First-order RC high-pass: C={c.id}, R={r.id}"
                if fc:
                    summ += f", fc ~ {fc:.2f} Hz"
                out.append(
                    BlockDetection(
                        block_type="rc_high_pass",
                        confidence=0.78,
                        component_ids=[r.id, c.id],
                        net_names=[other_c, mid, ctx.doc.ground_net],
                        evidence=[
                            f"{c.id} in series between {other_c} and {mid}",
                            f"{r.id} from {mid} to ground",
                        ],
                        assumptions=["Source/load impedances not modeled."],
                        parameters=params,
                        human_summary=summ,
                        match_features=["topology_series_C_shunt_R_to_ground"],
                    )
                )
    return out


def _positive_nets(ctx: MotifContext) -> set[str]:
    return set((ctx.rails or {}).get("positive_supply_nets", []))


def detect_decoupling_capacitor(ctx: MotifContext) -> list[BlockDetection]:
    """Capacitor directly between a positive rail net and ground."""
    out: list[BlockDetection] = []
    pos = _positive_nets(ctx)
    if not pos:
        return out
    for c in ctx.doc.components:
        if c.type.lower() != "capacitor" or len(c.pins) != 2:
            continue
        a, b = c.pins[0].node, c.pins[1].node
        if _gnd(ctx, a) and b in pos:
            rail = b
        elif _gnd(ctx, b) and a in pos:
            rail = a
        else:
            continue
        out.append(
            BlockDetection(
                block_type="decoupling_capacitor",
                confidence=0.74,
                component_ids=[c.id],
                net_names=[rail, ctx.doc.ground_net],
                evidence=[f"{c.id} connects {rail} to ground"],
                assumptions=["Assumes named net is a supply rail."],
                parameters={"rail_net": rail},
                human_summary=f"Likely supply decoupling: {c.id} from {rail} to ground.",
                match_features=["shunt_cap_rail_to_return"],
            )
        )
    return out


_PULL_IO = re.compile(r"(gpio|sda|scl|sdo|cs|mosi|miso|irq|int|nrst|rst|enable|en_|din|dout)", re.I)


def detect_pull_up_resistor(ctx: MotifContext) -> list[BlockDetection]:
    """Resistor from positive rail to a non-ground signal net (name heuristic)."""
    out: list[BlockDetection] = []
    pos = _positive_nets(ctx)
    if not pos:
        return out
    for r in ctx.doc.components:
        if r.type.lower() != "resistor" or len(r.pins) != 2:
            continue
        a, b = r.pins[0].node, r.pins[1].node
        if a in pos and not _gnd(ctx, b):
            rail, sig = a, b
        elif b in pos and not _gnd(ctx, a):
            rail, sig = b, a
        else:
            continue
        if not _PULL_IO.search(sig):
            continue
        out.append(
            BlockDetection(
                block_type="pull_up_resistor",
                confidence=0.68,
                component_ids=[r.id],
                net_names=[rail, sig],
                evidence=[f"{r.id} connects rail {rail} to {sig}"],
                assumptions=["Open-drain/collector context not verified."],
                parameters={"rail_net": rail, "signal_net": sig},
                human_summary=f"Possible pull-up: {r.id} from {rail} to {sig}.",
                match_features=["resistor_rail_to_floating_net"],
            )
        )
    return out


def detect_pull_down_resistor(ctx: MotifContext) -> list[BlockDetection]:
    """Resistor from a non-rail net to ground when the net name suggests a digital IO."""
    out: list[BlockDetection] = []
    pos = _positive_nets(ctx)
    for r in ctx.doc.components:
        if r.type.lower() != "resistor" or len(r.pins) != 2:
            continue
        a, b = r.pins[0].node, r.pins[1].node
        if _gnd(ctx, a) and not _gnd(ctx, b) and b not in pos:
            sig = b
        elif _gnd(ctx, b) and not _gnd(ctx, a) and a not in pos:
            sig = a
        else:
            continue
        if not _PULL_IO.search(sig):
            continue
        out.append(
            BlockDetection(
                block_type="pull_down_resistor",
                confidence=0.65,
                component_ids=[r.id],
                net_names=[sig, ctx.doc.ground_net],
                evidence=[f"{r.id} connects {sig} to ground"],
                assumptions=[],
                parameters={"signal_net": sig},
                human_summary=f"Possible pull-down: {r.id} from {sig} to ground.",
                match_features=["resistor_net_to_return"],
            )
        )
    return out

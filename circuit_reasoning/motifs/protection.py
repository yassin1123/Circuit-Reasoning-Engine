"""Supply and input protection motifs (conservative heuristics)."""

from __future__ import annotations

from circuit_reasoning.models import BlockDetection
from circuit_reasoning.motifs.context import MotifContext
from circuit_reasoning.utils.values import parse_si_value


def _is_ground(ctx: MotifContext, net: str) -> bool:
    return net.lower() == ctx.doc.ground_net.lower()


def detect_zener_shunt_regulator(ctx: MotifContext) -> list[BlockDetection]:
    """Series R from higher net to shunt node, zener from shunt node to ground (sketch)."""
    out: list[BlockDetection] = []
    zs = [c for c in ctx.doc.components if c.type.lower() == "zener" and len(c.pins) == 2]
    rs = [c for c in ctx.doc.components if c.type.lower() == "resistor" and len(c.pins) == 2]
    pos = set((ctx.rails or {}).get("positive_supply_nets") or [])

    for z in zs:
        za, zb = z.pins[0].node, z.pins[1].node
        if _is_ground(ctx, za):
            mid = zb
        elif _is_ground(ctx, zb):
            mid = za
        else:
            continue
        for r in rs:
            u, v = r.pins[0].node, r.pins[1].node
            if mid not in (u, v):
                continue
            hi = v if u == mid else u
            if _is_ground(ctx, hi):
                continue
            in_rail = hi in pos or any(x in hi.upper() for x in ("VIN", "V+", "RAW", "BUS"))
            if not in_rail and not pos:
                in_rail = True
            if not in_rail:
                continue
            vz = parse_si_value(z.value, "generic") if z.value else None
            params: dict = {"zener": z.id, "series_resistor": r.id, "regulated_node": mid, "input_net": hi}
            if vz is not None:
                params["nominal_zener_v"] = vz
            summ = f"Zener shunt regulator sketch: {r.id} from `{hi}` to `{mid}`, {z.id} to ground."
            out.append(
                BlockDetection(
                    block_type="zener_shunt_regulator",
                    confidence=0.74,
                    component_ids=[z.id, r.id],
                    net_names=[hi, mid, ctx.doc.ground_net],
                    evidence=[
                        f"{r.id} series element between `{hi}` and `{mid}`",
                        f"{z.id} clamps `{mid}` toward ground",
                    ],
                    assumptions=["Polarity of zener vs rail not fully validated from labels alone."],
                    parameters=params,
                    human_summary=summ,
                    match_features=["series_R_shunt_zener_to_ground"],
                )
            )
            break
    return out


def detect_reverse_polarity_series_diode(ctx: MotifContext) -> list[BlockDetection]:
    """Diode in series on a named input feed (VIN/BATT/USB style nets)."""
    out: list[BlockDetection] = []
    keys = ("VIN", "BATT", "USB", "JACK", "EXT")

    def supplyish(net: str) -> bool:
        u = net.upper()
        return any(k in u for k in keys)

    for d in ctx.doc.components:
        if d.type.lower() != "diode" or len(d.pins) != 2:
            continue
        a, b = d.pins[0].node, d.pins[1].node
        chosen = None
        if supplyish(a) and not _is_ground(ctx, a):
            chosen = (a, b)
        elif supplyish(b) and not _is_ground(ctx, b):
            chosen = (b, a)
        if not chosen:
            continue
        ext, inner = chosen
        out.append(
            BlockDetection(
                block_type="reverse_polarity_diode",
                confidence=0.68,
                component_ids=[d.id],
                net_names=[ext, inner],
                evidence=[f"{d.id} in series between `{ext}` and `{inner}` on a supply-style net."],
                assumptions=["Anode/cathode orientation toward the load not inferred."],
                parameters={"diode": d.id, "external_net": ext, "protected_net": inner},
                human_summary=f"Possible reverse-polarity / OR-ing series diode ({d.id}).",
                match_features=["series_diode_on_input_feed"],
            )
        )
    return out


def detect_bulk_smoothing_capacitor(ctx: MotifContext) -> list[BlockDetection]:
    """Large capacitor on a DC rail or rectifier-style net name."""
    out: list[BlockDetection] = []
    pos = set((ctx.rails or {}).get("positive_supply_nets") or [])
    for c in ctx.doc.components:
        if c.type.lower() != "capacitor" or len(c.pins) != 2:
            continue
        ca, cb = c.pins[0].node, c.pins[1].node
        if _is_ground(ctx, ca) and not _is_ground(ctx, cb):
            railn = cb
        elif _is_ground(ctx, cb) and not _is_ground(ctx, ca):
            railn = ca
        else:
            continue
        cv = parse_si_value(c.value, "capacitance")
        if cv is None or cv < 4.7e-6:
            continue
        ru = railn.upper()
        railish = railn in pos or any(x in ru for x in ("VDC", "V+", "BUS", "RAW", "RECT", "HV", "P24", "P12"))
        if not railish:
            continue
        out.append(
            BlockDetection(
                block_type="bulk_smoothing_capacitor",
                confidence=0.66,
                component_ids=[c.id],
                net_names=[railn, ctx.doc.ground_net],
                evidence=[
                    f"{c.id} ({c.value}) from `{railn}` to ground — typical bulk/smoothing role at this scale.",
                ],
                assumptions=["AC ripple and ESR not modeled."],
                parameters={"capacitor": c.id, "rail_net": railn, "capacitance_f": cv},
                human_summary=f"Bulk / smoothing capacitor candidate: {c.id} on `{railn}`.",
                match_features=["large_shunt_cap_to_ground_on_dc_rail"],
            )
        )
    return out

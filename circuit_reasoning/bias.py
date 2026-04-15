"""Basic bias / DC hints for MVP blocks (no full DC simulation)."""

from __future__ import annotations

from typing import Any

from circuit_reasoning.models import BlockDetection, CircuitDocument
from circuit_reasoning.utils.values import parse_si_value

_VBE_NPN = 0.65


def _rail_voltage_from_source(doc: CircuitDocument, rail_net: str) -> float | None:
    """If a voltage_source connects rail_net to ground, return its value (V)."""
    g = doc.ground_net
    for c in doc.components:
        if c.type.lower() != "voltage_source" or len(c.pins) != 2:
            continue
        a, b = c.pins[0].node, c.pins[1].node
        if rail_net in (a, b) and g in (a, b):
            return parse_si_value(c.value, "generic")
    return None


def attach_mvp_calculations(
    doc: CircuitDocument,
    rails: dict[str, Any],
    block: BlockDetection,
) -> BlockDetection:
    """Populate `parameters['calculations']` for structured JSON."""
    calc: dict[str, float | str] = {}
    t = block.block_type
    p = block.parameters
    pos_rails = set(rails.get("positive_supply_nets", []))

    if t == "voltage_follower":
        calc["gain_linear"] = 1.0
    elif t in ("non_inverting_amplifier", "inverting_amplifier"):
        g = p.get("gain_approx")
        if isinstance(g, (int, float)):
            calc["gain_linear"] = float(g)
    elif t in ("rc_low_pass", "rc_high_pass"):
        fc = p.get("fc_hz")
        if isinstance(fc, (int, float)):
            calc["fc_hz"] = float(fc)
    elif t == "voltage_divider":
        r = p.get("vout_over_vin_approx")
        if isinstance(r, (int, float)):
            calc["divider_output_ratio"] = float(r)
            calc["note"] = "Vtap / V(high) when the high node is the divider input."
    elif t in ("transistor_switch", "relay_driver"):
        rb_id = p.get("base_resistor")
        drive_net = p.get("base_drive_net")
        if rb_id:
            rb = next((x for x in doc.components if x.id == rb_id), None)
            rb_ohms = parse_si_value(rb.value, "resistance") if rb else None
            V_drv: float | None = None
            if drive_net and drive_net in pos_rails:
                V_drv = _rail_voltage_from_source(doc, drive_net)
            if V_drv is None and doc.metadata.assumed_supply_voltage_v is not None:
                V_drv = float(doc.metadata.assumed_supply_voltage_v)
            if V_drv is not None and rb_ohms and rb_ohms > 0:
                ib = (V_drv - _VBE_NPN) / rb_ohms
                calc["assumed_driver_high_v"] = V_drv
                calc["base_bias_current_a"] = round(ib, 9)
                calc["base_bias_current_ma"] = round(ib * 1e3, 6)
            else:
                calc["bias_note"] = (
                    "Ib not computed: need base resistor value, "
                    "base_drive_net on a listed positive rail with a voltage_source to ground, "
                    "or metadata.assumed_supply_voltage_v."
                )

    if calc:
        block.parameters = {**block.parameters, "calculations": calc}
    return block

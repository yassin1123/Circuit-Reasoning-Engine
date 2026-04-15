"""Motif registry with staged detection order (higher-priority motifs first)."""

from __future__ import annotations

from circuit_reasoning.models import BlockDetection
from circuit_reasoning.motifs.advanced import (
    detect_ac_coupling_capacitor,
    detect_active_low_pass,
    detect_common_emitter_amplifier,
    detect_comparator_with_hysteresis,
    detect_emitter_follower,
    detect_linear_regulator_stage,
    detect_low_side_nmos_switch,
    detect_zener_clamp,
)
from circuit_reasoning.motifs.context import MotifContext
from circuit_reasoning.motifs.op_amp import (
    detect_comparator_like,
    detect_inverting_amp,
    detect_non_inverting_amp,
    detect_voltage_follower,
)
from circuit_reasoning.motifs.passive import (
    detect_decoupling_capacitor,
    detect_pull_down_resistor,
    detect_pull_up_resistor,
    detect_rc_highpass,
    detect_rc_lowpass,
    detect_voltage_dividers,
)
from circuit_reasoning.motifs.power import detect_bridge_rectifier
from circuit_reasoning.motifs.protection import (
    detect_bulk_smoothing_capacitor,
    detect_reverse_polarity_series_diode,
    detect_zener_shunt_regulator,
)
from circuit_reasoning.motifs.switching import detect_transistor_switch


def suppress_comparator_when_linear(blocks: list[BlockDetection]) -> list[BlockDetection]:
    """Drop comparator_like for op-amps already covered by a linear closed-loop motif."""
    linear = {"non_inverting_amplifier", "inverting_amplifier", "voltage_follower", "comparator_with_hysteresis"}
    covered: set[str] = set()
    for b in blocks:
        if b.block_type in linear:
            oid = b.parameters.get("opamp")
            if isinstance(oid, str):
                covered.add(oid)
    out: list[BlockDetection] = []
    for b in blocks:
        if b.block_type == "comparator_like":
            oid = b.parameters.get("opamp")
            if isinstance(oid, str) and oid in covered:
                continue
        out.append(b)
    return out


def suppress_switch_when_common_emitter(blocks: list[BlockDetection]) -> list[BlockDetection]:
    """Down-rank/drop switch labels when a CE amplifier claims same transistor."""
    ce_transistors = {
        b.parameters.get("transistor")
        for b in blocks
        if b.block_type in {"common_emitter_amplifier", "emitter_follower"}
    }
    ce_transistors = {x for x in ce_transistors if isinstance(x, str)}
    out: list[BlockDetection] = []
    for b in blocks:
        if b.block_type in {"transistor_switch", "relay_driver"}:
            qid = next((cid for cid in b.component_ids if cid.upper().startswith("Q")), None)
            if qid and qid in ce_transistors:
                b.rejected_hypotheses.append(
                    "Competing transistor amplifier motif claims this transistor; switch interpretation deprioritized."
                )
                b.confidence = round(max(0.35, b.confidence * 0.72), 4)
        out.append(b)
    return out


def suppress_redundant_specializations(blocks: list[BlockDetection]) -> list[BlockDetection]:
    """Remove noisier overlaps when a stronger specialized motif exists."""
    # If rc_high_pass owns a capacitor, drop generic ac_coupling_capacitor on same cap.
    hp_caps: set[str] = set()
    shunt_zs: set[str] = set()
    for b in blocks:
        if b.block_type == "rc_high_pass":
            for cid in b.component_ids:
                if cid.upper().startswith("C"):
                    hp_caps.add(cid)
        if b.block_type == "zener_shunt_regulator":
            zid = b.parameters.get("zener")
            if isinstance(zid, str):
                shunt_zs.add(zid)
    out: list[BlockDetection] = []
    for b in blocks:
        if b.block_type == "ac_coupling_capacitor" and any(cid in hp_caps for cid in b.component_ids):
            continue
        if b.block_type == "zener_clamp":
            z = b.parameters.get("clamp_device")
            if isinstance(z, str) and z in shunt_zs:
                continue
        out.append(b)
    return out


def detect_mvp_motifs(ctx: MotifContext) -> list[BlockDetection]:
    blocks: list[BlockDetection] = []
    detectors = [
        detect_voltage_follower,
        detect_non_inverting_amp,
        detect_inverting_amp,
        detect_comparator_like,
        detect_comparator_with_hysteresis,
        detect_voltage_dividers,
        detect_rc_lowpass,
        detect_rc_highpass,
        detect_ac_coupling_capacitor,
        detect_active_low_pass,
        detect_pull_up_resistor,
        detect_pull_down_resistor,
        detect_decoupling_capacitor,
        detect_emitter_follower,
        detect_common_emitter_amplifier,
        detect_transistor_switch,
        detect_low_side_nmos_switch,
        detect_bridge_rectifier,
        detect_linear_regulator_stage,
        detect_zener_clamp,
        detect_zener_shunt_regulator,
        detect_reverse_polarity_series_diode,
        detect_bulk_smoothing_capacitor,
    ]
    for fn in detectors:
        blocks.extend(fn(ctx))
    blocks = suppress_comparator_when_linear(blocks)
    blocks = suppress_switch_when_common_emitter(blocks)
    blocks = suppress_redundant_specializations(blocks)
    blocks.sort(key=lambda b: -b.confidence)
    return blocks


def detect_all_motifs(ctx: MotifContext) -> list[BlockDetection]:
    return detect_mvp_motifs(ctx)

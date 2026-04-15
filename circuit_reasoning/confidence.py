"""Evidence-based confidence refinement and motif overlap handling."""

from __future__ import annotations

from circuit_reasoning.graph import CircuitGraph
from circuit_reasoning.models import BlockDetection, CircuitDocument
from circuit_reasoning.utils.values import parse_si_value


def _motif_value_penalty(block: BlockDetection) -> float:
    """Reduce confidence when parsed values missing for calculable motifs."""
    t = block.block_type
    p = block.parameters
    if t in ("non_inverting_amplifier", "inverting_amplifier"):
        if p.get("gain_approx") is None:
            return 0.75
    if t in ("rc_low_pass", "rc_high_pass"):
        if p.get("fc_hz") is None:
            return 0.8
    if t == "voltage_divider":
        if p.get("vout_over_vin_approx") is None:
            return 0.82
    return 1.0


def _pin_evidence_factor(block: BlockDetection) -> float:
    if "explicit_opamp_pins" in block.match_features:
        return 1.05
    if "inferred_pin_order" in block.match_features:
        return 0.88
    return 1.0


def apply_confidence_refinement(
    doc: CircuitDocument,
    g: CircuitGraph,
    rails: dict,
    blocks: list[BlockDetection],
) -> list[BlockDetection]:
    rails = rails or {}
    pos = rails.get("positive_supply_nets") or []
    rail_certainty = 0.9 if pos else 0.75

    out: list[BlockDetection] = []
    for b in blocks:
        structural = 1.0 if (b.match_features or b.evidence) else 0.92
        pe = _pin_evidence_factor(b)
        ctx_agree = 1.02 if b.block_type in ("decoupling_capacitor", "bulk_smoothing_capacitor") and pos else 1.0
        ambiguity_penalty = 1.0
        if b.alternative_interpretations:
            ambiguity_penalty -= min(0.12, 0.04 * len(b.alternative_interpretations))
        if b.rejected_hypotheses:
            ambiguity_penalty -= min(0.1, 0.03 * len(b.rejected_hypotheses))
        ambiguity_penalty = max(0.72, ambiguity_penalty)
        factors: dict[str, float] = {
            "base_motif": round(b.confidence, 4),
            "rail_context": rail_certainty,
            "structural_match": structural,
            "pin_inference_tier": pe,
            "context_agreement": ctx_agree,
            "ambiguity_penalty": ambiguity_penalty,
            "competition_penalty": 1.0,
        }
        mult = _motif_value_penalty(b) * pe * structural * ctx_agree * ambiguity_penalty
        factors["value_parse"] = _motif_value_penalty(b)
        factors["pin_evidence"] = pe
        new_conf = min(0.98, b.confidence * mult * (0.95 + 0.05 * rail_certainty))
        b.confidence = round(new_conf, 4)
        b.confidence_factors.update(factors)
        out.append(b)
    refined = resolve_motif_overlaps(out)
    return sorted(refined, key=lambda x: -x.confidence)


def resolve_motif_overlaps(blocks: list[BlockDetection]) -> list[BlockDetection]:
    """Downgrade lower-confidence blocks that heavily share components with higher ones."""
    ordered = sorted(blocks, key=lambda x: -x.confidence)
    claimed: set[str] = set()
    for b in ordered:
        sid = set(b.component_ids)
        if not sid:
            continue
        ov = sid & claimed
        frac = len(ov) / len(sid) if sid else 0
        if frac > 0.49 and len(sid) > 1:
            scale = 1.0 - 0.35 * frac
            b.rejected_hypotheses.append(
                f"Shares {len(ov)} component(s) with higher-confidence detections; confidence scaled down."
            )
            b.confidence = round(b.confidence * scale, 4)
            b.confidence_factors["competition_penalty"] = round(scale, 4)
        claimed |= sid
    return ordered


def annotate_value_parse_features(doc: CircuitDocument, blocks: list[BlockDetection]) -> None:
    """Populate match_features from value parse success before confidence."""
    by_id = {c.id: c for c in doc.components}
    for b in blocks:
        ok = True
        for cid in b.component_ids:
            c = by_id.get(cid)
            if not c or not c.value:
                continue
            kind = "resistance" if c.type.lower() == "resistor" else "capacitance" if c.type.lower() == "capacitor" else "generic"
            if c.type.lower() in ("resistor", "capacitor", "inductor"):
                if parse_si_value(c.value, kind if kind != "generic" else "generic") is None:
                    ok = False
                    b.missing_features.append(f"unparsed_value:{cid}")
        if ok and b.component_ids:
            b.match_features.append("values_parseable")

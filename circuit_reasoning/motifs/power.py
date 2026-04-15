"""Power-path motifs."""

from __future__ import annotations

from itertools import combinations

from circuit_reasoning.models import BlockDetection
from circuit_reasoning.motifs.context import MotifContext


def detect_bridge_rectifier(ctx: MotifContext) -> list[BlockDetection]:
    """Four diodes forming a degree-2 ring on four nets (subset when extra diodes exist)."""
    diodes = [c for c in ctx.doc.components if c.type.lower() == "diode" and len(c.pins) == 2]
    if len(diodes) < 4:
        return []
    pool = diodes if len(diodes) <= 14 else diodes[:14]

    for combo in combinations(pool, 4):
        nets: set[str] = set()
        for d in combo:
            nets.add(d.pins[0].node)
            nets.add(d.pins[1].node)
        if len(nets) != 4:
            continue
        deg: dict[str, int] = {n: 0 for n in nets}
        for d in combo:
            a, b = d.pins[0].node, d.pins[1].node
            deg[a] += 1
            deg[b] += 1
        if all(v == 2 for v in deg.values()):
            ids = [d.id for d in combo]
            return [
                BlockDetection(
                    block_type="bridge_rectifier",
                    confidence=0.72,
                    component_ids=ids,
                    net_names=sorted(nets),
                    evidence=["four diodes forming degree-2 ring on four nets"],
                    assumptions=["AC source and DC load not validated from topology alone."],
                    parameters={},
                    human_summary=f"Possible full-bridge rectifier using {', '.join(ids)}.",
                    match_features=["four_diode_ring"],
                )
            ]
    return []

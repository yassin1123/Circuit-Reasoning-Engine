"""Heuristic signal / power path hints (best-effort, not SPICE)."""

from __future__ import annotations

import re

from circuit_reasoning.graph import CircuitGraph
from circuit_reasoning.models import CircuitDocument


def infer_signal_path_hints(doc: CircuitDocument, g: CircuitGraph) -> dict[str, object]:
    """Identify likely input nets by name and list reachable components (BFS)."""
    input_pattern = re.compile(r"^(in|vin|sig|sensor|adc|ain|mic)", re.I)
    seeds = [n for n in g.net_names if input_pattern.match(n or "")]
    visited_nets: set[str] = set()
    visited_comps: set[str] = set()
    frontier = list(seeds)
    while frontier:
        net = frontier.pop()
        if net in visited_nets:
            continue
        visited_nets.add(net)
        for cid in g.components_sharing_net(net):
            if cid in visited_comps:
                continue
            visited_comps.add(cid)
            for nn in g.nets_for_component(cid):
                if nn not in visited_nets:
                    frontier.append(nn)
    return {
        "seed_nets": seeds,
        "reachable_nets": sorted(visited_nets),
        "reachable_components": sorted(visited_comps),
    }


def summarize_for_report(hints: dict[str, object]) -> str:
    if not hints.get("seed_nets"):
        return "No nets matched common input-name heuristics (vin, in, sig, ...)."
    return (
        f"From nets {hints['seed_nets']}, {len(hints.get('reachable_components', []))} "
        f"components appear in the same connected subgraph."
    )

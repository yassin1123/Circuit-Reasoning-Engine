"""Coarse functional segmentation from the component graph."""

from __future__ import annotations

import networkx as nx

from circuit_reasoning.graph import CircuitGraph
from circuit_reasoning.models import CircuitDocument, Segment


def segment_circuit(doc: CircuitDocument, g: CircuitGraph) -> list[Segment]:
    proj = g.component_component_projection()
    subgraphs = list(nx.connected_components(proj))
    out: list[Segment] = []
    for i, comp_set in enumerate(subgraphs):
        ids = sorted(comp_set)
        types = {x.type.lower() for x in doc.components if x.id in comp_set}
        label = "mixed_cluster"
        if "voltage_source" in types:
            label = "excitation_or_supply_cluster"
        if "bjt" in types or "mosfet" in types:
            label = "switching_cluster"
        if "opamp" in types or "ic" in types:
            label = "active_analog_cluster"
        if "diode" in types and len(types) <= 2:
            label = "rectification_or_protection_cluster"
        out.append(
            Segment(
                segment_id=f"seg_{i+1}",
                label=label,
                component_ids=ids,
                confidence=0.62,
            )
        )
    return out

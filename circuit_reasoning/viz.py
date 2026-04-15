"""Export connectivity for Cytoscape.js (block-colored components)."""

from __future__ import annotations

from typing import Any

from circuit_reasoning.graph import CircuitGraph
from circuit_reasoning.models import BlockDetection, CircuitDocument

_BLOCK_PALETTE: list[str] = [
    "#2563eb",
    "#059669",
    "#d97706",
    "#dc2626",
    "#7c3aed",
    "#db2777",
    "#0d9488",
    "#4f46e5",
]

_NET_COLOR = "#64748b"


def _block_color_index(blocks: list[BlockDetection], cid: str) -> int | None:
    for i, b in enumerate(blocks):
        if cid in b.component_ids:
            return i % len(_BLOCK_PALETTE)
    return None


def build_cytoscape_payload(
    doc: CircuitDocument,
    g: CircuitGraph,
    blocks: list[BlockDetection],
) -> dict[str, Any]:
    """Bipartite graph as Cytoscape elements + style hints."""
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    seen_e: set[tuple[str, str]] = set()

    for c in doc.components:
        cid = c.id
        nid = f"comp:{cid}"
        bi = _block_color_index(blocks, cid)
        color = _BLOCK_PALETTE[bi] if bi is not None else "#475569"
        blk_types = [b.block_type for b in blocks if cid in b.component_ids]
        node_el: dict[str, Any] = {
            "data": {
                "id": nid,
                "label": cid,
                "kind": "component",
                "comp_type": c.type,
                "block_types": blk_types,
                "color": color,
            }
        }
        lay = c.layout or {}
        if isinstance(lay, dict) and "x" in lay and "y" in lay:
            try:
                node_el["position"] = {"x": float(lay["x"]), "y": float(lay["y"])}
            except (TypeError, ValueError):
                pass
        nodes.append(node_el)
        for p in c.pins:
            nn = f"net:{p.node}"
            ekey = (nid, nn)
            if ekey not in seen_e:
                seen_e.add(ekey)
                edges.append({"data": {"id": f"e-{cid}-{p.node}", "source": nid, "target": nn}})

    for net in g.net_names:
        nn = f"net:{net}"
        nodes.append(
            {
                "data": {
                    "id": nn,
                    "label": net,
                    "kind": "net",
                    "color": _NET_COLOR,
                }
            }
        )

    return {
        "elements": {"nodes": nodes, "edges": edges},
        "style": {
            "componentDefault": {"background-color": "data(color)", "label": "data(label)"},
            "netDefault": {"background-color": _NET_COLOR, "shape": "ellipse", "label": "data(label)"},
        },
    }

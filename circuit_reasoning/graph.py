"""Bipartite component-net graph and rail detection."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import networkx as nx

from circuit_reasoning.models import CircuitDocument
from circuit_reasoning.utils.values import parse_si_value


def _comp_node(cid: str) -> str:
    return f"C:{cid}"


def _net_node(net: str) -> str:
    return f"N:{net}"


@dataclass
class CircuitGraph:
    """Bipartite graph: component nodes C:id, net nodes N:net."""

    bipartite: nx.Graph
    ground_net: str
    component_ids: list[str] = field(default_factory=list)
    net_names: list[str] = field(default_factory=list)

    def components_sharing_net(self, net: str) -> list[str]:
        nn = _net_node(net)
        if nn not in self.bipartite:
            return []
        return [
            self.bipartite.nodes[n]["component_id"]
            for n in self.bipartite.neighbors(nn)
            if self.bipartite.nodes[n].get("bipartite") == 0
        ]

    def nets_for_component(self, cid: str) -> list[str]:
        cn = _comp_node(cid)
        if cn not in self.bipartite:
            return []
        out: list[str] = []
        for n in self.bipartite.neighbors(cn):
            if self.bipartite.nodes[n].get("bipartite") == 1:
                out.append(self.bipartite.nodes[n]["net"])
        return out

    def component_component_projection(self) -> nx.Graph:
        """Components are adjacent if they share a net."""
        g = nx.Graph()
        for cid in self.component_ids:
            g.add_node(cid)
        for net in self.net_names:
            comps = self.components_sharing_net(net)
            for i, a in enumerate(comps):
                for b in comps[i + 1 :]:
                    g.add_edge(a, b, shared_net=net)
        return g

    def summary(self) -> dict[str, Any]:
        return {
            "num_components": len(self.component_ids),
            "num_nets": len(self.net_names),
            "num_edges": self.bipartite.number_of_edges(),
            "ground_net": self.ground_net,
        }


def build_circuit_graph(doc: CircuitDocument) -> CircuitGraph:
    B = nx.Graph()
    comp_ids = [c.id for c in doc.components]
    nets = sorted(doc.net_set())
    ground = doc.ground_net

    for cid in comp_ids:
        B.add_node(_comp_node(cid), bipartite=0, component_id=cid)
    for net in nets:
        B.add_node(_net_node(net), bipartite=1, net=net, is_ground=(net.lower() == ground.lower()))

    for c in doc.components:
        cn = _comp_node(c.id)
        for p in c.pins:
            B.add_edge(cn, _net_node(p.node))

    return CircuitGraph(bipartite=B, ground_net=ground, component_ids=comp_ids, net_names=nets)


def _net_lower(n: str) -> str:
    return n.lower()


def detect_rails(doc: CircuitDocument, g: CircuitGraph) -> dict[str, Any]:
    """
    Heuristic rail classification from net names (MVP).
    Does not solve full multi-domain power planning.
    """
    positive: list[str] = []
    negative: list[str] = []
    returns: list[str] = []

    pos_tokens = (
        "vcc",
        "vdd",
        "vbat",
        "vbatt",
        "+5v",
        "+3.3",
        "+12",
        "+5",
        "rail",
        "v+",
        "avdd",
        "dvdd",
        "vdc",
        "rect",
        "bus",
        "raw",
    )
    neg_tokens = ("vee", "v-", "vss", "-12", "-5v", "avss")
    ret_tokens = ("gnd", "ground", "com", "0", "agnd", "dgnd")

    for n in g.net_names:
        low = _net_lower(n)
        if any(t in low for t in pos_tokens):
            positive.append(n)
        elif any(t in low for t in neg_tokens):
            negative.append(n)
        elif low == doc.ground_net.lower():
            returns.append(n)
        elif low in ret_tokens or low == "0" or "gnd" in low or low.endswith("com"):
            returns.append(n)

    # De-duplicate if a net matched multiple buckets (prefer positive)
    pos_set, neg_set, ret_set = set(positive), set(negative), set(returns)
    ret_set -= pos_set | neg_set
    neg_set -= pos_set

    all_returns = set(ret_set)
    if doc.ground_net:
        all_returns.add(doc.ground_net)

    inferred_pos: set[str] = set()
    vsrc: list[dict[str, Any]] = []
    gl = doc.ground_net.lower()
    for c in doc.components:
        if c.type.lower() != "voltage_source" or len(c.pins) != 2:
            continue
        a, b = c.pins[0].node, c.pins[1].node
        if a.lower() == gl:
            rail, ref = b, a
        elif b.lower() == gl:
            rail, ref = a, b
        else:
            continue
        vv = parse_si_value(c.value, "generic")
        inferred_pos.add(rail)
        vsrc.append({"id": c.id, "positive_net": rail, "reference_net": ref, "voltage_v": vv})
    pos_set |= inferred_pos

    return {
        "ground_net": doc.ground_net,
        "positive_supply_nets": sorted(pos_set),
        "negative_supply_nets": sorted(neg_set),
        "return_nets": sorted(all_returns),
        "voltage_sources": vsrc,
    }


def infer_rail_nets(g: CircuitGraph) -> set[str]:
    """Positive supply nets only (for legacy motif heuristics)."""
    dummy = CircuitDocument(components=[], nodes=[], ground_net=g.ground_net)
    return set(detect_rails(dummy, g)["positive_supply_nets"])

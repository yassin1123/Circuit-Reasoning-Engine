"""Heuristic component role tags from topology and rails."""

from __future__ import annotations

from typing import Any

from circuit_reasoning.graph import CircuitGraph
from circuit_reasoning.models import CircuitDocument


def enrich_component_roles(doc: CircuitDocument, g: CircuitGraph, rails: dict[str, Any]) -> dict[str, list[str]]:
    """Return map component_id -> role tag strings."""
    pos = set(rails.get("positive_supply_nets", []))
    gnd = doc.ground_net.lower()
    roles: dict[str, list[str]] = {c.id: [] for c in doc.components}

    for c in doc.components:
        if len(c.pins) < 2:
            continue
        nets = [p.node for p in c.pins]
        t = c.type.lower()
        if t == "resistor":
            a, b = nets[0], nets[1]
            if a.lower() == gnd or b.lower() == gnd:
                other = b if a.lower() == gnd else a
                if other in pos:
                    roles[c.id].append("rail_to_return_resistor")
                else:
                    roles[c.id].append("possible_bias_or_pull_down_leg")
            elif a in pos or b in pos:
                roles[c.id].append("possible_pull_up_or_bias_to_rail")
        elif t == "capacitor":
            a, b = nets[0], nets[1]
            if a.lower() == gnd or b.lower() == gnd:
                other = b if a.lower() == gnd else a
                if other in pos:
                    roles[c.id].append("likely_decoupling_cap")
                else:
                    roles[c.id].append("shunt_capacitor_to_return")
    return roles


def roles_summary(role_map: dict[str, list[str]]) -> dict[str, Any]:
    return {"component_roles": role_map, "num_tagged": sum(1 for v in role_map.values() if v)}

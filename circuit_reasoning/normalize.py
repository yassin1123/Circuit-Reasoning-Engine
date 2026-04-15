"""Layer 1: Normalize JSON dict, SPICE-like netlist, or manual graph into CircuitDocument."""

from __future__ import annotations

import re
from typing import Any

from circuit_reasoning.models import CircuitDocument, CircuitMetadata, Component, PinRef


def _norm_type(t: str) -> str:
    t = (t or "").strip().lower()
    aliases = {
        "r": "resistor",
        "res": "resistor",
        "c": "capacitor",
        "cap": "capacitor",
        "l": "inductor",
        "d": "diode",
        "zener": "zener",
        "zen": "zener",
        "dzen": "zener",
        "tvs": "tvs",
        "q": "bjt",
        "bjt": "bjt",
        "mosfet": "mosfet",
        "m": "mosfet",
        "u": "ic",
        "ic": "ic",
        "reg": "regulator",
        "ldo": "regulator",
        "linear_regulator": "regulator",
        "opamp": "opamp",
        "jumper": "jumper",
    }
    return aliases.get(t, t)


def from_json_dict(data: dict[str, Any]) -> CircuitDocument:
    """
    Expected shape:
    {
      "components": [{"id": "R1", "type": "resistor", "value": "10k", "pins": ["n1","n2"]}],
      "nodes": [...],
      "metadata": {...},
      "ground_net": "gnd"
    }
    Pins may be list of strings (net names) or list of {"node": "n1", "name": "1"}.
    """
    comps: list[Component] = []
    for c in data.get("components", []):
        pins_raw = c.get("pins", [])
        pins: list[PinRef] = []
        if pins_raw and isinstance(pins_raw[0], str):
            for i, node in enumerate(pins_raw):
                pins.append(PinRef(name=str(i + 1), node=node))
        else:
            for p in pins_raw:
                if isinstance(p, dict):
                    pins.append(PinRef(name=p.get("name", ""), node=p["node"]))
        skip_extra = {"id", "type", "value", "pins", "footprint", "model", "layout"}
        comps.append(
            Component(
                id=c["id"],
                type=_norm_type(c.get("type", "unknown")),
                value=c.get("value"),
                value_raw=c.get("value"),
                footprint=c.get("footprint"),
                model=c.get("model"),
                pins=pins,
                layout=c.get("layout"),
                extra={k: v for k, v in c.items() if k not in skip_extra},
            )
        )
    meta = data.get("metadata") or {}
    md = CircuitMetadata(
        title=meta.get("title"),
        source_format=meta.get("source_format"),
        notes=list(meta.get("notes", [])),
        assumed_supply_voltage_v=meta.get("assumed_supply_voltage_v"),
    )
    nodes = list(data.get("nodes", []))
    doc = CircuitDocument(
        components=comps,
        nodes=nodes,
        metadata=md,
        ground_net=str(data.get("ground_net", "gnd")),
    )
    # Merge discovered nets
    all_n = set(doc.nodes) | doc.net_set()
    doc.nodes = sorted(all_n)
    return doc


_SPICE_LINE = re.compile(
    r"^(?P<name>[A-Za-z][A-Za-z0-9]*)\s+"
    r"(?P<n1>\S+)\s+(?P<n2>\S+)\s+"
    r"(?P<rest>.+)$"
)


def _two_terminal(line: str) -> Component | None:
    m = _SPICE_LINE.match(line.strip())
    if not m:
        return None
    name = m.group("name")
    n1, n2, rest = m.group("n1"), m.group("n2"), m.group("rest").strip()
    prefix = name[0].upper()
    if prefix == "R":
        return Component(id=name, type="resistor", value=rest, pins=[PinRef(node=n1), PinRef(node=n2)])
    if prefix == "C":
        return Component(id=name, type="capacitor", value=rest, pins=[PinRef(node=n1), PinRef(node=n2)])
    if prefix == "L":
        return Component(id=name, type="inductor", value=rest, pins=[PinRef(node=n1), PinRef(node=n2)])
    if prefix == "V":
        return Component(id=name, type="voltage_source", value=rest, pins=[PinRef(node=n1), PinRef(node=n2)])
    return None


def from_spice_netlist(text: str, ground: str = "0") -> CircuitDocument:
    """Minimal SPICE subset: R/C/L/V two-terminal lines; subcircuits not supported."""
    comps: list[Component] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("*") or line.startswith("."):
            continue
        c = _two_terminal(line)
        if c:
            comps.append(c)
    doc = CircuitDocument(components=comps, nodes=[], ground_net=ground if ground != "0" else "0")
    doc.nodes = sorted(doc.net_set())
    return doc


def normalize_input(data: dict[str, Any] | str, *, ground_net: str | None = None) -> CircuitDocument:
    """Dispatch: dict -> JSON; str starting with . or * -> netlist; else assume JSON string."""
    if isinstance(data, dict):
        doc = from_json_dict(data)
        if ground_net:
            doc.ground_net = ground_net
        return doc
    s = data.strip()
    if s.startswith("{") or s.startswith("["):
        import json

        return from_json_dict(json.loads(s))
    return from_spice_netlist(s, ground=ground_net or "0")

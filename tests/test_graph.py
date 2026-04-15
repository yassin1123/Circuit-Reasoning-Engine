from __future__ import annotations

from circuit_reasoning.graph import build_circuit_graph, detect_rails
from circuit_reasoning.models import CircuitDocument, Component, PinRef
from circuit_reasoning.normalize import from_json_dict


def test_graph_counts():
    doc = from_json_dict(
        {
            "ground_net": "gnd",
            "components": [
                {"id": "R1", "type": "resistor", "value": "1k", "pins": ["a", "b"]},
                {"id": "R2", "type": "resistor", "value": "2k", "pins": ["b", "gnd"]},
            ],
        }
    )
    g = build_circuit_graph(doc)
    assert g.summary()["num_components"] == 2
    assert g.summary()["num_nets"] >= 3


def test_detect_rails_voltage_source():
    doc = CircuitDocument(
        ground_net="gnd",
        components=[
            Component(id="V1", type="voltage_source", value="5V", pins=[PinRef(node="vcc"), PinRef(node="gnd")]),
            Component(id="R1", type="resistor", value="10k", pins=[PinRef(node="vcc"), PinRef(node="out")]),
        ],
    )
    g = build_circuit_graph(doc)
    r = detect_rails(doc, g)
    assert "vcc" in r["positive_supply_nets"]

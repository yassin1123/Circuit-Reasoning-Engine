from __future__ import annotations

from circuit_reasoning.normalize import from_json_dict
from circuit_reasoning.validation import canonicalize_ground_nets


def test_from_json_pins_string_list():
    d = from_json_dict(
        {
            "ground_net": "gnd",
            "components": [{"id": "R1", "type": "r", "value": "1k", "pins": ["a", "b"]}],
        }
    )
    assert d.components[0].type == "resistor"
    assert len(d.components[0].pins) == 2


def test_canonicalize_gnd_aliases():
    d = from_json_dict(
        {
            "ground_net": "gnd",
            "components": [{"id": "R1", "type": "resistor", "value": "1k", "pins": ["GND", "sig"]}],
        }
    )
    c = canonicalize_ground_nets(d)
    assert c.components[0].pins[0].node == "gnd"

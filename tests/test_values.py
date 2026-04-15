from __future__ import annotations

import pytest

from circuit_reasoning.utils.values import parse_si_value, rc_cutoff_hz


@pytest.mark.parametrize(
    "raw,kind,expect",
    [
        ("10k", "resistance", 10e3),
        ("10K", "resistance", 10e3),
        ("4k7", "resistance", 4700.0),
        ("2k2", "resistance", 2200.0),
        ("4R7", "resistance", 4.7),
        ("470R", "resistance", 470.0),
        ("1Meg", "resistance", 1e6),
        ("100 nF", "capacitance", 100e-9),
        ("0.1uF", "capacitance", 0.1e-6),
        ("1 µF", "capacitance", 1e-6),
        ("22mH", "inductance", 22e-3),
        ("12V", "generic", 12.0),
        ("5 V", "generic", 5.0),
    ],
)
def test_parse_si_value(raw, kind, expect):
    v = parse_si_value(raw, kind)
    assert v is not None
    assert abs(v - expect) / max(expect, 1e-12) < 1e-6


def test_rc_cutoff():
    fc = rc_cutoff_hz(1000, 100e-9)
    assert fc is not None
    assert 1500 < fc < 1700

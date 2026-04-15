"""Parse R/C/L/V style values into SI floats; tolerate messy real-world strings."""

from __future__ import annotations

import math
import re
from typing import Literal

_UNIT_SCALE: dict[str, float] = {
    "f": 1e-15,
    "p": 1e-12,
    "n": 1e-9,
    "u": 1e-6,
    "µ": 1e-6,
    "m": 1e-3,
    "k": 1e3,
    "K": 1e3,
    "M": 1e6,
    "meg": 1e6,
    "Meg": 1e6,
    "MEG": 1e6,
    "g": 1e9,
    "G": 1e9,
}


def si_prefix(letter: str) -> float:
    return _UNIT_SCALE.get(letter, 1.0)


def _strip_noise(s: str) -> str:
    s = s.strip()
    s = re.sub(r"\s+", " ", s)
    s = s.replace("Ohm", "").replace("ohm", "").replace("Ω", "")
    s = s.replace("ohms", "").replace("Hertz", "Hz").replace("hertz", "Hz")
    return s.strip()


def parse_si_value(
    raw: str | None,
    kind: Literal["resistance", "capacitance", "inductance", "generic"] = "generic",
) -> float | None:
    """
    Parse values like 10k, 4k7, 4R7, 2k2, 1Meg, 100 nF, 0.1uF, 1 µF, 12V, 22mH.
    """
    if raw is None:
        return None
    s = _strip_noise(raw)
    if not s:
        return None

    m_volt = re.match(r"^([0-9.]+)\s*[vV]\s*$", s)
    if m_volt and kind == "generic":
        try:
            return float(m_volt.group(1))
        except ValueError:
            return None

    # 1Meg / 4Meg style
    m_meg = re.match(r"^([0-9.]+)\s*([mM][eE][gG])\s*$", s)
    if m_meg:
        try:
            return float(m_meg.group(1)) * 1e6
        except ValueError:
            return None

    # European 4k7 / 2k2 / 4R7 (R as decimal point for ohms)
    m_r = re.match(r"^(\d+)[rR](\d+)$", s, re.IGNORECASE)
    if m_r and kind == "resistance":
        return float(f"{m_r.group(1)}.{m_r.group(2)}")

    m_euro = re.match(r"^(\d+)[kKmMuUnNpPµ](\d+)$", s)
    if m_euro:
        whole = m_euro.group(1)
        frac = m_euro.group(2)
        letter = s[len(whole)]
        scale = si_prefix(letter)
        val = float(f"{whole}.{frac}") * scale
        return _coerce_kind(val, kind)

    # Spaced value + unit: "100 nF", "5 V"
    m_sp = re.match(
        r"^([0-9.]+)\s*([pPnNuUmMkKµ]?)\s*([fFhHrRvVlLmMhH]?)\s*$",
        s,
        re.IGNORECASE,
    )
    if m_sp:
        num_s, pref, suf = m_sp.group(1), m_sp.group(2) or "", (m_sp.group(3) or "").lower()
        try:
            num = float(num_s)
        except ValueError:
            return None
        mult = si_prefix(pref) if pref else 1.0
        val = num * mult
        suf = suf.lower()
        if suf in ("f",) or (kind == "capacitance" and pref and not suf):
            return val if kind in ("capacitance", "generic") else _coerce_kind(val, kind)
        if suf in ("h",) or (kind == "inductance" and pref):
            return val if kind in ("inductance", "generic") else _coerce_kind(val, kind)
        if suf in ("v",):
            return val if kind == "generic" else None
        if suf in ("r",) or (kind == "resistance" and pref):
            return val if kind in ("resistance", "generic") else _coerce_kind(val, kind)

    # Compact: 100nF, 10K, 470R
    m2 = re.match(
        r"^([0-9.]+)\s*([pPnNuUmMkKµ]?)([fFhHrR]?)$",
        s.replace(" ", ""),
        re.IGNORECASE,
    )
    if m2:
        num_s, pref, suf = m2.group(1), m2.group(2) or "", (m2.group(3) or "").upper()
        try:
            num = float(num_s)
        except ValueError:
            return None
        mult = si_prefix(pref) if pref else 1.0
        val = num * mult
        suf_u = suf.upper()
        if suf_u == "F" or (kind == "capacitance" and pref and not suf):
            return val if kind in ("capacitance", "generic") else None
        if suf_u == "H" or (kind == "inductance" and pref and not suf):
            return val if kind in ("inductance", "generic") else None
        if suf_u == "R" and kind == "resistance":
            return val
        if kind == "resistance" and (pref in _UNIT_SCALE or s[-1:].upper() in "KMR"):
            return val
        if kind == "capacitance":
            return val if suf_u == "F" or pref else None
        if kind == "inductance":
            return val if suf_u == "H" or pref else None
        if kind == "generic":
            return val

    try:
        return float(s.replace(" ", ""))
    except ValueError:
        pass

    return None


def _coerce_kind(val: float, kind: str) -> float | None:
    if kind == "generic":
        return val
    return val


def parse_value_tail(raw: str | None) -> tuple[float | None, str]:
    """Return (numeric value if any, remainder text for tolerance/rating comments)."""
    if not raw:
        return None, ""
    s = raw.strip()
    m = re.match(r"^([0-9.]+[pPnNuUmMkKµa-zA-Z\s]*?)(.*)$", s)
    if not m:
        return None, s
    main, tail = m.group(1).strip(), m.group(2).strip()
    v = parse_si_value(main, "generic")
    return v, tail


def rc_cutoff_hz(r_ohms: float, c_farads: float) -> float | None:
    if r_ohms <= 0 or c_farads <= 0:
        return None
    return 1.0 / (2.0 * math.pi * r_ohms * c_farads)

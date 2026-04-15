"""Layer 6: Symbolic formulas and numeric parameter attachment (sympy)."""

from __future__ import annotations

from typing import Any

from sympy import Symbol, pi as spi, simplify
from sympy.printing.latex import latex

from circuit_reasoning.models import BlockDetection


def _sym_non_inverting_gain() -> tuple[str, str]:
    rf, rg = Symbol("R_f"), Symbol("R_g")
    expr = 1 + rf / rg
    return str(simplify(expr)), latex(simplify(expr))


def enrich_block_parameters(block: BlockDetection) -> BlockDetection:
    """Add symbolic formulas where useful; keep numeric params from detectors."""
    extra: dict[str, Any] = dict(block.parameters)
    if block.block_type == "non_inverting_amplifier":
        s, ltx = _sym_non_inverting_gain()
        extra["gain_symbolic"] = s
        extra["gain_latex"] = ltx
    elif block.block_type == "inverting_amplifier":
        rf, ri = Symbol("R_f"), Symbol("R_in")
        expr = -(rf / ri)
        extra["gain_symbolic"] = str(simplify(expr))
        extra["gain_latex"] = latex(simplify(expr))
    elif block.block_type == "rc_low_pass" or block.block_type == "rc_high_pass":
        r, c = Symbol("R"), Symbol("C")
        fc = 1 / (2 * spi * r * c)
        extra["fc_symbolic"] = str(simplify(fc))
        extra["fc_latex"] = latex(simplify(fc))
    block.parameters = extra
    return block

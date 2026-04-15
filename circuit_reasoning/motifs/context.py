"""Shared context for motif detectors."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from circuit_reasoning.graph import CircuitGraph
from circuit_reasoning.models import CircuitDocument


@dataclass
class MotifContext:
    doc: CircuitDocument
    graph: CircuitGraph
    rails: dict[str, Any] = field(default_factory=dict)

    def comp(self, cid: str):
        for c in self.doc.components:
            if c.id == cid:
                return c
        return None

    def comps_by_type(self, *types: str) -> list:
        tset = {t.lower() for t in types}
        return [c for c in self.doc.components if c.type.lower() in tset]

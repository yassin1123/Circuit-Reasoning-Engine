"""Standard internal circuit representation and reasoning outputs."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class PinRef(BaseModel):
    """Logical pin on a component."""

    name: str = ""
    node: str


class Component(BaseModel):
    """One circuit element after normalization."""

    id: str
    type: str
    value: str | None = None
    value_raw: str | None = Field(
        default=None,
        description="Original value string before normalization, if preserved.",
    )
    footprint: str | None = None
    model: str | None = None
    pins: list[PinRef] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)
    layout: dict[str, Any] | None = Field(
        default=None,
        description="Optional geometry for overlays: e.g. {\"x\":0,\"y\":0,\"w\":10,\"h\":8}",
    )


class CircuitMetadata(BaseModel):
    """Optional provenance and source hints."""

    title: str | None = None
    source_format: str | None = None
    notes: list[str] = Field(default_factory=list)
    assumed_supply_voltage_v: float | None = Field(
        default=None,
        description="Assumed driver/rail high level (V) for base bias when not inferable from sources.",
    )


class CircuitDocument(BaseModel):
    """Canonical internal format: components, nets, pins, values, metadata."""

    components: list[Component] = Field(default_factory=list)
    nodes: list[str] = Field(default_factory=list)
    metadata: CircuitMetadata = Field(default_factory=CircuitMetadata)
    ground_net: str = "gnd"

    def net_set(self) -> set[str]:
        s = set(self.nodes)
        for c in self.components:
            for p in c.pins:
                s.add(p.node)
        return s


class BlockDetection(BaseModel):
    """One recognized motif / functional block (auditable)."""

    block_type: str
    confidence: float = Field(ge=0.0, le=1.0)
    component_ids: list[str] = Field(default_factory=list)
    net_names: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    parameters: dict[str, Any] = Field(default_factory=dict)
    human_summary: str = ""
    match_features: list[str] = Field(default_factory=list)
    missing_features: list[str] = Field(default_factory=list)
    alternative_interpretations: list[str] = Field(default_factory=list)
    rejected_hypotheses: list[str] = Field(default_factory=list)
    confidence_factors: dict[str, float] = Field(default_factory=dict)
    modernization_hints: list[str] = Field(default_factory=list)


class Warning(BaseModel):
    """Structured warning."""

    severity: Literal["info", "warning", "risk"] = "warning"
    code: str
    message: str
    related_components: list[str] = Field(default_factory=list)
    related_nets: list[str] = Field(default_factory=list)
    confidence: float | None = Field(default=None, description="Model certainty for this warning, 0-1.")
    suggestion: str | None = None


class Segment(BaseModel):
    """Coarse functional region."""

    segment_id: str
    label: str
    component_ids: list[str] = Field(default_factory=list)
    confidence: float = 0.65


class ReasoningReport(BaseModel):
    """Full analysis output."""

    circuit_title: str | None = None
    rails: dict[str, Any] = Field(default_factory=dict)
    graph: dict[str, Any] = Field(default_factory=dict)
    blocks: list[BlockDetection] = Field(default_factory=list)
    warnings: list[Warning] = Field(default_factory=list)
    segments: list[Segment] = Field(default_factory=list)
    signal_path_summary: dict[str, Any] = Field(default_factory=dict)
    modernization_hints: list[str] = Field(default_factory=list)
    confidence: float = 0.0
    input_quality_score: float = 0.0
    analysis_completeness_score: float = 0.0
    limiting_factors: list[str] = Field(default_factory=list)
    markdown: str = ""
    markdown_concise: str = ""
    markdown_executive: str = ""
    cytoscape: dict[str, Any] = Field(default_factory=dict)


def report_to_json_dict(rep: ReasoningReport, *, mode: str = "full") -> dict[str, Any]:
    """
    Structured machine-readable output (no markdown by default).
    mode: 'machine' (minimal), 'customer' (adds summaries), 'full' (all fields).
    """
    base: dict[str, Any] = {
        "circuit_title": rep.circuit_title,
        "rails": rep.rails,
        "graph": rep.graph,
        "confidence": rep.confidence,
        "input_quality_score": rep.input_quality_score,
        "analysis_completeness_score": rep.analysis_completeness_score,
        "limiting_factors": rep.limiting_factors,
        "blocks": [b.model_dump() for b in rep.blocks],
        "warnings": [w.model_dump() for w in rep.warnings],
    }
    if mode in ("customer", "full"):
        base["segments"] = [s.model_dump() for s in rep.segments]
        base["signal_path_summary"] = rep.signal_path_summary
        base["modernization_hints"] = rep.modernization_hints
    if mode == "full":
        base["markdown_concise"] = rep.markdown_concise
        base["markdown_executive"] = rep.markdown_executive
        if rep.cytoscape:
            base["cytoscape"] = rep.cytoscape
    return base

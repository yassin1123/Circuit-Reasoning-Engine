"""Circuit Reasoning Engine — topology motifs, rails, confidence, JSON + Markdown."""

from circuit_reasoning.engine import (
    CircuitReasoningEngine,
    analyze_circuit,
    analyze_from_dict,
)
from circuit_reasoning.models import CircuitDocument, ReasoningReport, report_to_json_dict
from circuit_reasoning.reporting import (
    render_all_reports,
    render_markdown_concise,
    render_markdown_engineering,
    render_markdown_executive,
)

__all__ = [
    "CircuitReasoningEngine",
    "analyze_circuit",
    "analyze_from_dict",
    "CircuitDocument",
    "ReasoningReport",
    "report_to_json_dict",
    "render_all_reports",
    "render_markdown_concise",
    "render_markdown_engineering",
    "render_markdown_executive",
]

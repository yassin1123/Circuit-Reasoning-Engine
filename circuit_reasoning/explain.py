"""Backward-compatible exports; primary renderers live in `reporting`."""

from __future__ import annotations

from circuit_reasoning.models import ReasoningReport
from circuit_reasoning.reporting import (
    render_all_reports,
    render_markdown_concise,
    render_markdown_engineering,
    render_markdown_executive,
)


def optional_llm_narrate(report: ReasoningReport, *, llm_callable=None) -> str:
    """Optional LLM narrator over structured facts only."""
    base = render_markdown_engineering(report)
    if llm_callable is None:
        return base
    prompt = (
        "You are an electronics engineer. Turn the following structured circuit analysis "
        "into a concise report. Do not invent facts; only elaborate on what is given.\n\n"
        + base
    )
    return llm_callable(prompt)


def render_markdown_summary(rep: ReasoningReport) -> str:
    """Default public markdown (engineering depth)."""
    return render_markdown_engineering(rep)


__all__ = [
    "optional_llm_narrate",
    "render_markdown_summary",
    "render_all_reports",
    "render_markdown_concise",
    "render_markdown_engineering",
    "render_markdown_executive",
]

"""Post-process motif list to drop redundant / misleading labels."""

from __future__ import annotations

from circuit_reasoning.models import BlockDetection


def suppress_feedback_as_divider(blocks: list[BlockDetection]) -> list[BlockDetection]:
    """
    Two resistors from output to inv to ground read as a voltage divider topologically,
    but in a non-inverting amp they are the feedback network, not an independent divider.
    """
    fb_parts: set[str] = set()
    for b in blocks:
        if b.block_type == "non_inverting_amplifier":
            fb_parts.update(b.component_ids)

    out: list[BlockDetection] = []
    for b in blocks:
        if b.block_type == "voltage_divider" and fb_parts.issuperset(set(b.component_ids)):
            continue
        out.append(b)
    return out

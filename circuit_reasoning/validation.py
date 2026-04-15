"""Input validation, net canonicalization, and structural checks."""

from __future__ import annotations

from collections import Counter

from circuit_reasoning.models import CircuitDocument, Component, PinRef, Warning


_GROUND_ALIASES = frozenset(
    {"gnd", "ground", "agnd", "dgnd", "vgnd", "vss", "com", "0", "earth"}
)


def canonicalize_ground_nets(doc: CircuitDocument) -> CircuitDocument:
    """Map common return-net aliases onto doc.ground_net."""
    g = doc.ground_net
    new_comps: list[Component] = []
    for c in doc.components:
        new_pins = []
        for p in c.pins:
            nn = p.node
            if nn.lower() in _GROUND_ALIASES or nn.lower() == g.lower():
                nn = g
            new_pins.append(PinRef(name=p.name, node=nn))
        new_comps.append(
            Component(
                id=c.id,
                type=c.type,
                value=c.value,
                value_raw=c.value_raw,
                footprint=c.footprint,
                model=c.model,
                pins=new_pins,
                extra=c.extra,
                layout=c.layout,
            )
        )
    all_n: set[str] = set(doc.nodes)
    for c in new_comps:
        for p in c.pins:
            all_n.add(p.node)
    return CircuitDocument(
        components=new_comps,
        nodes=sorted(all_n),
        metadata=doc.metadata,
        ground_net=g,
    )


def validate_document(doc: CircuitDocument) -> list[Warning]:
    """Non-fatal issues; engine merges these into the report."""
    w: list[Warning] = []
    ids = [c.id for c in doc.components]
    dup = [k for k, v in Counter(ids).items() if v > 1]
    for d in dup:
        w.append(
            Warning(
                severity="warning",
                code="duplicate_component_id",
                message=f"Duplicate component id `{d}` appears {Counter(ids)[d]} times.",
                related_components=[d],
                suggestion="Ensure unique reference designators before analysis.",
            )
        )

    known = {
        "resistor",
        "capacitor",
        "inductor",
        "diode",
        "zener",
        "tvs",
        "bjt",
        "mosfet",
        "regulator",
        "ic",
        "opamp",
        "voltage_source",
        "current_source",
        "jumper",
        "unknown",
    }
    for c in doc.components:
        if c.type.lower() not in known:
            w.append(
                Warning(
                    severity="info",
                    code="unknown_component_type",
                    message=f"{c.id}: type `{c.type}` not in known set - motif coverage may be limited.",
                    related_components=[c.id],
                    suggestion="Use normalized types (resistor, capacitor, opamp, ...).",
                )
            )
        n_pins = len(c.pins)
        if n_pins < 2 and c.type.lower() in ("resistor", "capacitor", "inductor", "diode", "voltage_source"):
            w.append(
                Warning(
                    severity="warning",
                    code="insufficient_pins",
                    message=f"{c.id}: two-terminal device has only {n_pins} pin(s).",
                    related_components=[c.id],
                    confidence=0.9,
                    suggestion="Provide two net connections for passive and source components.",
                )
            )
        if c.type.lower() in ("opamp", "ic") and n_pins < 3:
            w.append(
                Warning(
                    severity="warning",
                    code="insufficient_pins",
                    message=f"{c.id}: op-amp/IC has {n_pins} pins; need at least 3 (+, -, out) for topology reasoning.",
                    related_components=[c.id],
                    confidence=0.85,
                    suggestion="Add pin objects with names +, -, out or three pins in order.",
                )
            )

    nets_from_pins: set[str] = set()
    for c in doc.components:
        for p in c.pins:
            nets_from_pins.add(p.node)
    orphan = [n for n in doc.nodes if n not in nets_from_pins]
    for n in orphan[:20]:
        w.append(
            Warning(
                severity="info",
                code="orphan_net_in_list",
                message=f"Net `{n}` listed in nodes but not connected to any component pin.",
                related_nets=[n],
                suggestion="Remove stale net entries or connect pins.",
            )
        )
    return w

# Web demo

```bash
pip install -e ".[demo]"
uvicorn demo.app:app --reload --port 8765
```

Open http://127.0.0.1:8765 — paste JSON matching `CircuitDocument` shape, click **Analyze**.

## Layout overlay (optional)

Add per-component geometry in JSON:

```json
{
  "id": "R1",
  "type": "resistor",
  "value": "10k",
  "pins": ["a", "b"],
  "layout": { "x": 10, "y": 20, "w": 40, "h": 16 }
}
```

Downstream tools can use `layout` for SVG overlays; the core engine treats it as opaque metadata.

"""FastAPI demo: POST /analyze with JSON body -> markdown + JSON modes."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from circuit_reasoning.engine import CircuitReasoningEngine
from circuit_reasoning.models import report_to_json_dict

app = FastAPI(title="Circuit Reasoning Engine Demo")
_engine = CircuitReasoningEngine()
_DEMO_ROOT = Path(__file__).resolve().parent
_PROJECT_ROOT = _DEMO_ROOT.parent
_EXAMPLES_DIR = _PROJECT_ROOT / "examples"


class AnalyzeBody(BaseModel):
    circuit: dict


@app.get("/", response_class=HTMLResponse)
def index():
    index_path = _DEMO_ROOT / "static" / "index.html"
    if not index_path.exists():
        return HTMLResponse("<p>Missing static/index.html</p>", status_code=500)
    return HTMLResponse(index_path.read_text(encoding="utf-8"))


@app.get("/examples")
def list_examples():
    if not _EXAMPLES_DIR.is_dir():
        return {"examples": []}
    names = sorted(d.name for d in _EXAMPLES_DIR.iterdir() if d.is_dir() and (d / "circuit.json").is_file())
    return {"examples": [{"id": n} for n in names]}


@app.get("/examples/{name}/circuit.json")
def get_example_circuit(name: str):
    path = _EXAMPLES_DIR / name / "circuit.json"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Unknown example")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=500, detail=f"Invalid JSON: {e}") from e


@app.post("/analyze")
def analyze(body: AnalyzeBody):
    try:
        rep = _engine.analyze(body.circuit)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {
        "markdown_engineering": rep.markdown,
        "markdown_concise": rep.markdown_concise,
        "markdown_executive": rep.markdown_executive,
        "json_machine": report_to_json_dict(rep, mode="machine"),
        "json_customer": report_to_json_dict(rep, mode="customer"),
        "json_full": report_to_json_dict(rep, mode="full"),
    }


# Optional static mount for assets
_static = _DEMO_ROOT / "static"
if _static.is_dir():
    app.mount("/static", StaticFiles(directory=str(_static)), name="static")

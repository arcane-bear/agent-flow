"""Exporter smoke tests."""

import json

from agent_flow import Flow, LLMStep, TransformStep
from agent_flow.exporters import to_html, to_json, to_mermaid


def _build_flow() -> Flow:
    return (
        Flow("pipeline")
        .add(LLMStep("research", prompt="Research {input}"))
        .add(TransformStep("extract", transform=lambda x: x.get("text") if isinstance(x, dict) else x, depends_on=["research"]))
        .add(LLMStep("summarize", prompt="Summarize: {extract}", depends_on=["extract"]))
    )


def test_mermaid_contains_nodes_and_edges():
    flow = _build_flow()
    mm = to_mermaid(flow)
    assert "flowchart TD" in mm
    assert "research" in mm
    assert "research --> extract" in mm.replace("_", "")  # ids are sanitized
    assert "extract --> summarize" in mm.replace("_", "")


def test_json_roundtrip():
    flow = _build_flow()
    run = flow.run(initial_input="agent frameworks")
    payload = json.loads(to_json(flow, run))
    assert payload["flow_name"] == "pipeline"
    assert len(payload["steps"]) == 3
    assert payload["run"]["total_tokens"] >= 1
    assert len(payload["run"]["results"]) == 3


def test_html_is_self_contained():
    flow = _build_flow()
    run = flow.run(initial_input="test")
    html = to_html(flow, run)
    assert "<!doctype html>" in html
    assert "flow-data" in html
    assert "pipeline" in html
    # Embedded data must parse
    import re
    m = re.search(r'id="flow-data"[^>]*>(.*?)</script>', html, re.DOTALL)
    assert m, "flow-data script not found"
    data = json.loads(m.group(1).replace("<\\/", "</"))
    assert data["flow_name"] == "pipeline"
    assert data["run"]["status"] == "completed"


def test_html_without_run():
    flow = _build_flow()
    html = to_html(flow)
    assert "pipeline" in html
    assert "flow-data" in html

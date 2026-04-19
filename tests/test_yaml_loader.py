"""YAML loader tests."""

from pathlib import Path

import pytest

from agent_flow.yaml_loader import build_flow, load_flow


def test_build_linear_flow():
    spec = {
        "name": "demo",
        "steps": [
            {"name": "r", "type": "llm", "prompt": "Research {input}"},
            {"name": "t", "type": "transform", "transform": "text_of", "depends_on": ["r"]},
            {"name": "s", "type": "llm", "prompt": "Summarize: {t}", "depends_on": ["t"]},
        ],
    }
    flow = build_flow(spec)
    result = flow.run(initial_input="agents")
    assert result.status.value == "completed"
    assert [s.name for s in flow.steps()] == ["r", "t", "s"]


def test_parallel_and_conditional():
    spec = {
        "name": "multi",
        "steps": [
            {
                "name": "fan",
                "type": "parallel",
                "branches": [
                    {"name": "a", "type": "transform", "transform": "upper"},
                    {"name": "b", "type": "transform", "transform": "length"},
                ],
            },
            {
                "name": "branch",
                "type": "conditional",
                "predicate": "truthy",
                "depends_on": ["fan"],
                "if_true": {"name": "ok", "type": "transform", "transform": "identity"},
                "if_false": {"name": "nope", "type": "transform", "transform": "identity"},
            },
        ],
    }
    flow = build_flow(spec)
    result = flow.run(initial_input="hello")
    assert result.status.value == "completed"


def test_unknown_type_raises():
    with pytest.raises(ValueError, match="Unknown step type"):
        build_flow({"steps": [{"name": "x", "type": "bogus"}]})


def test_load_flow_from_file(tmp_path: Path):
    p = tmp_path / "flow.yaml"
    p.write_text(
        "name: tiny\n"
        "steps:\n"
        "  - name: echo\n"
        "    type: transform\n"
        "    transform: upper\n"
    )
    flow = load_flow(p)
    result = flow.run(initial_input="x")
    assert result.results[0].output == "X"

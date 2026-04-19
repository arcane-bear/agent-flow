"""CLI smoke tests via click's test runner."""

import json
from pathlib import Path

from click.testing import CliRunner

from agent_flow.cli import main

WORKFLOW_YAML = """\
name: cli-demo
steps:
  - name: research
    type: llm
    prompt: "Research {input}"
    model: mock-llm
  - name: extract
    type: transform
    transform: text_of
    depends_on: [research]
  - name: summarize
    type: llm
    prompt: "Summarize: {extract}"
    depends_on: [extract]
"""


def test_cli_run_emits_json(tmp_path: Path):
    workflow = tmp_path / "flow.yaml"
    workflow.write_text(WORKFLOW_YAML)
    runner = CliRunner()
    result = runner.invoke(main, ["run", str(workflow), "--input", "agent frameworks", "--quiet"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["run"]["status"] == "completed"
    assert len(payload["run"]["results"]) == 3


def test_cli_run_writes_html_and_json(tmp_path: Path):
    workflow = tmp_path / "flow.yaml"
    workflow.write_text(WORKFLOW_YAML)
    out_json = tmp_path / "run.json"
    out_html = tmp_path / "flow.html"
    runner = CliRunner()
    result = runner.invoke(main, [
        "run", str(workflow),
        "--input", "hello",
        "-o", str(out_json),
        "--html", str(out_html),
    ])
    assert result.exit_code == 0, result.output
    assert out_json.exists()
    assert out_html.exists()
    html_text = out_html.read_text()
    assert "flow-data" in html_text
    assert "cli-demo" in html_text


def test_cli_viz_from_run_log(tmp_path: Path):
    workflow = tmp_path / "flow.yaml"
    workflow.write_text(WORKFLOW_YAML)
    run_log = tmp_path / "run.json"
    runner = CliRunner()
    r1 = runner.invoke(main, ["run", str(workflow), "-o", str(run_log), "--quiet"])
    assert r1.exit_code == 0
    out_html = tmp_path / "viz.html"
    r2 = runner.invoke(main, ["viz", str(run_log), "-o", str(out_html), "--format", "html"])
    assert r2.exit_code == 0, r2.output
    assert out_html.exists()
    assert "cli-demo" in out_html.read_text()


def test_cli_list_steps(tmp_path: Path):
    workflow = tmp_path / "flow.yaml"
    workflow.write_text(WORKFLOW_YAML)
    runner = CliRunner()
    result = runner.invoke(main, ["list-steps", str(workflow)])
    assert result.exit_code == 0, result.output
    assert "research" in result.output
    assert "summarize" in result.output

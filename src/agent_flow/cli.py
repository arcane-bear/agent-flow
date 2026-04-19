"""Command-line interface for agent-flow."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import click

from agent_flow import __version__
from agent_flow.core import Flow, FlowRun, StepResult, StepStatus
from agent_flow.exporters import to_html, to_json, to_mermaid
from agent_flow.yaml_loader import load_flow


@click.group()
@click.version_option(__version__, prog_name="agent-flow")
def main() -> None:
    """Define, execute, and visualize multi-step AI agent workflows."""


@main.command()
@click.argument("workflow", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--input", "initial_input", default=None, help="Initial input string passed to entry steps.")
@click.option("--output", "-o", type=click.Path(path_type=Path), default=None,
              help="Write the run result JSON to this file (defaults to stdout).")
@click.option("--html", type=click.Path(path_type=Path), default=None,
              help="Also write an interactive HTML visualization to this path.")
@click.option("--mermaid", type=click.Path(path_type=Path), default=None,
              help="Also write a Mermaid diagram to this path.")
@click.option("--quiet", is_flag=True, help="Suppress per-step progress output.")
def run(
    workflow: Path,
    initial_input: Optional[str],
    output: Optional[Path],
    html: Optional[Path],
    mermaid: Optional[Path],
    quiet: bool,
) -> None:
    """Execute a YAML workflow and emit the run log."""
    flow = load_flow(workflow)
    if not quiet:
        click.echo(f"→ Running flow {flow.name!r} ({len(flow.steps())} steps)")
    run_result = flow.run(initial_input=initial_input)
    if not quiet:
        _print_summary(run_result)

    payload = to_json(flow, run_result)
    if output:
        output.write_text(payload, encoding="utf-8")
        click.echo(f"  wrote run log → {output}")
    else:
        click.echo(payload)

    if html:
        html_path = Path(html)
        html_path.write_text(to_html(flow, run_result), encoding="utf-8")
        click.echo(f"  wrote visualization → {html_path}")
    if mermaid:
        Path(mermaid).write_text(to_mermaid(flow, run_result), encoding="utf-8")
        click.echo(f"  wrote mermaid → {mermaid}")

    if run_result.status == StepStatus.FAILED:
        sys.exit(1)


@main.command()
@click.argument("source", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--output", "-o", type=click.Path(path_type=Path), required=True,
              help="Write the visualization here.")
@click.option("--format", "fmt", type=click.Choice(["html", "mermaid", "json"]), default="html")
def viz(source: Path, output: Path, fmt: str) -> None:
    """Produce a visualization from a run log (JSON) or a workflow YAML.

    If SOURCE is a YAML workflow the visualization shows the static DAG.
    If SOURCE is a run log produced by `agent-flow run`, it shows full
    per-step timing, tokens, inputs, and outputs.
    """
    flow, run_result = _load_source(source)
    if fmt == "html":
        output.write_text(to_html(flow, run_result), encoding="utf-8")
    elif fmt == "mermaid":
        output.write_text(to_mermaid(flow, run_result), encoding="utf-8")
    else:
        output.write_text(to_json(flow, run_result), encoding="utf-8")
    click.echo(f"wrote {fmt} → {output}")


@main.command("list-steps")
@click.argument("workflow", type=click.Path(exists=True, dir_okay=False, path_type=Path))
def list_steps(workflow: Path) -> None:
    """Print the static DAG of a workflow without running it."""
    flow = load_flow(workflow)
    for s in flow.steps():
        deps = ", ".join(s.depends_on) or "—"
        click.echo(f"{s.name:<24} type={s.step_type:<12} deps={deps}")


def _load_source(path: Path) -> tuple[Flow, FlowRun | None]:
    text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if suffix in {".yaml", ".yml"}:
        return load_flow(path), None
    if suffix == ".json":
        return _flow_from_run_log(json.loads(text))
    raise click.ClickException(f"Unsupported file type: {suffix}")


def _flow_from_run_log(payload: dict) -> tuple[Flow, FlowRun | None]:
    """Reconstruct a lightweight Flow from a run-log JSON for visualization only."""
    from agent_flow.steps import FunctionStep

    flow_name = payload.get("flow_name", "flow")
    flow = Flow(flow_name)
    step_defs = payload.get("steps") or (payload.get("run") or {}).get("steps") or []
    for sd in step_defs:
        s = FunctionStep(name=sd["name"], fn=lambda x=None: x, depends_on=sd.get("depends_on") or [])
        s.step_type = sd.get("type", "function")
        s.model = sd.get("model")
        flow.add(s)

    run_payload = payload.get("run") or (payload if "results" in payload else None)
    if not run_payload:
        return flow, None

    results = [
        StepResult(
            step_name=r["step_name"],
            step_type=r.get("step_type", "step"),
            status=StepStatus(r.get("status", "completed")),
            input=r.get("input"),
            output=r.get("output"),
            duration_ms=float(r.get("duration_ms", 0.0)),
            tokens=int(r.get("tokens", 0)),
            model=r.get("model"),
            error=r.get("error"),
            started_at=r.get("started_at"),
            finished_at=r.get("finished_at"),
            metadata=r.get("metadata") or {},
        )
        for r in run_payload.get("results", [])
    ]
    run_result = FlowRun(
        flow_name=run_payload.get("flow_name", flow_name),
        run_id=run_payload.get("run_id", "unknown"),
        started_at=float(run_payload.get("started_at") or 0.0),
        finished_at=float(run_payload.get("finished_at") or 0.0),
        duration_ms=float(run_payload.get("duration_ms") or 0.0),
        results=results,
        status=StepStatus(run_payload.get("status", "completed")),
        error=run_payload.get("error"),
    )
    return flow, run_result


def _print_summary(run_result: FlowRun) -> None:
    for r in run_result.results:
        status_color = {
            StepStatus.COMPLETED: "green",
            StepStatus.FAILED: "red",
            StepStatus.SKIPPED: "yellow",
        }.get(r.status, "white")
        click.echo(
            f"  {click.style('●', fg=status_color)} "
            f"{r.step_name:<22} {r.step_type:<11} "
            f"{r.duration_ms:>7.1f}ms  {r.tokens:>4}t"
        )
    click.echo(
        f"✓ {run_result.status.value} · "
        f"{run_result.duration_ms:.1f}ms total · "
        f"{run_result.total_tokens} tokens"
    )


if __name__ == "__main__":
    main()

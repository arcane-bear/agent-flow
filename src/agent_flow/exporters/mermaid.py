"""Render a Flow (and optional run results) as a Mermaid flowchart."""

from __future__ import annotations

from typing import Optional

from agent_flow.core import Flow, FlowRun, StepStatus

_SHAPE_BY_TYPE = {
    "llm": ("([", "])"),
    "transform": ("[", "]"),
    "conditional": ("{", "}"),
    "parallel": ("[/", "/]"),
    "function": ("[", "]"),
}

_STATUS_CLASS = {
    StepStatus.COMPLETED: "ok",
    StepStatus.FAILED: "err",
    StepStatus.SKIPPED: "skip",
    StepStatus.RUNNING: "run",
    StepStatus.PENDING: "pend",
}


def to_mermaid(flow: Flow, run: Optional[FlowRun] = None) -> str:
    """Return a Mermaid `flowchart TD` string for the given flow."""
    lines = ["flowchart TD"]
    results_by_name = {r.step_name: r for r in run.results} if run else {}

    for step in flow.steps():
        shape_open, shape_close = _SHAPE_BY_TYPE.get(step.step_type, ("[", "]"))
        label = step.name
        if step.model:
            label = f"{label}<br/><i>{step.model}</i>"
        if step.name in results_by_name:
            r = results_by_name[step.name]
            label = f"{label}<br/>{r.duration_ms:.0f}ms · {r.tokens}t"
        lines.append(f'    {_safe_id(step.name)}{shape_open}"{label}"{shape_close}')

    for step in flow.steps():
        for dep in step.depends_on:
            lines.append(f"    {_safe_id(dep)} --> {_safe_id(step.name)}")

    if run:
        for name, r in results_by_name.items():
            cls = _STATUS_CLASS.get(r.status, "pend")
            lines.append(f"    class {_safe_id(name)} {cls}")
        lines.append("    classDef ok fill:#d1fadf,stroke:#12b76a,color:#054f31;")
        lines.append("    classDef err fill:#fee4e2,stroke:#f04438,color:#7a271a;")
        lines.append("    classDef skip fill:#eaecf0,stroke:#98a2b3,color:#344054;")
        lines.append("    classDef run fill:#fef0c7,stroke:#f79009,color:#7a2e0e;")
        lines.append("    classDef pend fill:#f2f4f7,stroke:#d0d5dd,color:#475467;")

    return "\n".join(lines)


def _safe_id(name: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in name) or "n"

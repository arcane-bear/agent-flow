"""Build a Flow from a YAML workflow definition.

YAML schema (minimal):

    name: research-pipeline
    steps:
      - name: research
        type: llm
        prompt: "Research {input}"
        model: mock-llm
      - name: extract
        type: transform
        transform: strip           # registered transform
        depends_on: [research]
      - name: summarize
        type: llm
        prompt: "Summarize: {extract}"
        depends_on: [extract]

Type-specific keys:
  llm        : prompt, system, model
  transform  : transform (name from TRANSFORMS registry)
  function   : function (name from FUNCTIONS registry)
  conditional: predicate (registry), if_true (inline step), if_false (inline step, optional)
  parallel   : branches (list of inline steps)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict

import yaml

from agent_flow.core import Flow, Step
from agent_flow.steps import (
    ConditionalStep,
    FunctionStep,
    LLMStep,
    ParallelStep,
    TransformStep,
)

TRANSFORMS: Dict[str, Callable[[Any], Any]] = {
    "identity": lambda x: x,
    "strip": lambda x: (x.strip() if isinstance(x, str) else x),
    "upper": lambda x: (x.upper() if isinstance(x, str) else x),
    "lower": lambda x: (x.lower() if isinstance(x, str) else x),
    "length": lambda x: (len(x) if hasattr(x, "__len__") else 0),
    "json_keys": lambda x: list(x.keys()) if isinstance(x, dict) else [],
    "text_of": lambda x: x.get("text") if isinstance(x, dict) else str(x),
    "word_count": lambda x: len(str(x).split()),
}

FUNCTIONS: Dict[str, Callable[..., Any]] = {
    "echo": lambda x: x,
    "noop": lambda: None,
}

PREDICATES: Dict[str, Callable[[Any], bool]] = {
    "truthy": lambda x: bool(x),
    "is_long": lambda x: len(str(x)) > 200,
    "is_short": lambda x: len(str(x)) <= 200,
    "has_text": lambda x: bool(_as_text(x)),
}


def _as_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict) and "text" in value:
        return str(value["text"])
    return str(value or "")


def load_flow(path: str | Path) -> Flow:
    raw = Path(path).read_text(encoding="utf-8")
    data = yaml.safe_load(raw)
    return build_flow(data)


def build_flow(spec: Dict[str, Any]) -> Flow:
    if not isinstance(spec, dict) or "steps" not in spec:
        raise ValueError("YAML spec must be a mapping with a top-level 'steps' list")
    flow = Flow(spec.get("name", "flow"))
    for step_spec in spec["steps"]:
        flow.add(_build_step(step_spec))
    return flow


def _build_step(spec: Dict[str, Any]) -> Step:
    if not isinstance(spec, dict):
        raise ValueError(f"Step spec must be a mapping, got {type(spec).__name__}")
    name = spec.get("name")
    if not name:
        raise ValueError("Every step needs a 'name'")
    stype = spec.get("type", "function")
    depends_on = spec.get("depends_on") or []

    if stype == "llm":
        return LLMStep(
            name=name,
            prompt=spec.get("prompt", ""),
            system=spec.get("system", ""),
            model=spec.get("model"),
            depends_on=depends_on,
        )
    if stype == "transform":
        tname = spec.get("transform", "identity")
        fn = TRANSFORMS.get(tname)
        if fn is None:
            raise ValueError(f"Unknown transform {tname!r}. Registered: {list(TRANSFORMS)}")
        return TransformStep(name=name, transform=fn, depends_on=depends_on)
    if stype == "function":
        fname = spec.get("function", "echo")
        fn = FUNCTIONS.get(fname)
        if fn is None:
            raise ValueError(f"Unknown function {fname!r}. Registered: {list(FUNCTIONS)}")
        return FunctionStep(name=name, fn=fn, depends_on=depends_on)
    if stype == "conditional":
        pname = spec.get("predicate", "truthy")
        predicate = PREDICATES.get(pname)
        if predicate is None:
            raise ValueError(f"Unknown predicate {pname!r}. Registered: {list(PREDICATES)}")
        if_true_spec = spec.get("if_true")
        if not if_true_spec:
            raise ValueError(f"Conditional step {name!r} requires 'if_true'")
        return ConditionalStep(
            name=name,
            predicate=predicate,
            if_true=_build_step(if_true_spec),
            if_false=_build_step(spec["if_false"]) if spec.get("if_false") else None,
            depends_on=depends_on,
        )
    if stype == "parallel":
        branches = spec.get("branches") or []
        if not branches:
            raise ValueError(f"Parallel step {name!r} requires a non-empty 'branches' list")
        return ParallelStep(
            name=name,
            branches=[_build_step(b) for b in branches],
            max_workers=int(spec.get("max_workers", 4)),
            depends_on=depends_on,
        )
    raise ValueError(f"Unknown step type {stype!r}")


def register_transform(name: str, fn: Callable[[Any], Any]) -> None:
    TRANSFORMS[name] = fn


def register_function(name: str, fn: Callable[..., Any]) -> None:
    FUNCTIONS[name] = fn


def register_predicate(name: str, fn: Callable[[Any], bool]) -> None:
    PREDICATES[name] = fn


__all__ = [
    "load_flow",
    "build_flow",
    "register_transform",
    "register_function",
    "register_predicate",
    "TRANSFORMS",
    "FUNCTIONS",
    "PREDICATES",
]

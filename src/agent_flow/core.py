"""Core DAG execution engine for agent-flow."""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Sequence, Union


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class StepResult:
    """Captures everything interesting about a single step execution."""

    step_name: str
    step_type: str
    status: StepStatus = StepStatus.PENDING
    input: Any = None
    output: Any = None
    duration_ms: float = 0.0
    tokens: int = 0
    model: Optional[str] = None
    error: Optional[str] = None
    started_at: Optional[float] = None
    finished_at: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        d["input"] = _safe_serialize(self.input)
        d["output"] = _safe_serialize(self.output)
        return d


def _safe_serialize(value: Any) -> Any:
    """Best-effort conversion of arbitrary values to JSON-safe primitives."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (list, tuple)):
        return [_safe_serialize(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _safe_serialize(v) for k, v in value.items()}
    try:
        return repr(value)
    except Exception:
        return f"<unserializable {type(value).__name__}>"


class Step:
    """Base class for workflow steps.

    Subclasses implement `run(context)` and return the step's output. The Flow
    engine handles timing, logging, and propagating results into context.
    """

    step_type: str = "step"

    def __init__(
        self,
        name: str,
        depends_on: Optional[Sequence[str]] = None,
        model: Optional[str] = None,
    ) -> None:
        self.name = name
        self.depends_on: List[str] = list(depends_on) if depends_on else []
        self.model = model

    def run(self, context: Dict[str, Any]) -> Any:
        raise NotImplementedError

    def describe(self) -> Dict[str, Any]:
        """Static description used for visualization before execution."""
        return {
            "name": self.name,
            "type": self.step_type,
            "depends_on": list(self.depends_on),
            "model": self.model,
        }


@dataclass
class FlowRun:
    """Result of executing a Flow. Holds every StepResult plus aggregate stats."""

    flow_name: str
    run_id: str
    started_at: float
    finished_at: float
    duration_ms: float
    results: List[StepResult]
    status: StepStatus
    error: Optional[str] = None

    @property
    def total_tokens(self) -> int:
        return sum(r.tokens for r in self.results)

    def to_dict(self, steps_definition: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        return {
            "flow_name": self.flow_name,
            "run_id": self.run_id,
            "status": self.status.value,
            "error": self.error,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "duration_ms": self.duration_ms,
            "total_tokens": self.total_tokens,
            "steps": steps_definition or [],
            "results": [r.to_dict() for r in self.results],
        }


class Flow:
    """A DAG of steps that can be defined fluently and executed.

    Example:
        Flow("research-pipeline")
            .step("research", research_fn)
            .step("summarize", summarize_fn, depends_on=["research"])
            .step("format", format_fn, depends_on=["summarize"])
            .run()
    """

    def __init__(self, name: str = "flow") -> None:
        self.name = name
        self._steps: Dict[str, Step] = {}
        self._order: List[str] = []

    def add(self, step: Step) -> "Flow":
        if step.name in self._steps:
            raise ValueError(f"Duplicate step name: {step.name!r}")
        self._steps[step.name] = step
        self._order.append(step.name)
        return self

    def step(
        self,
        name: str,
        fn: Union[Step, Callable[..., Any]],
        depends_on: Optional[Sequence[str]] = None,
        model: Optional[str] = None,
    ) -> "Flow":
        """Register a step. `fn` can be a Step instance or a plain callable."""
        if isinstance(fn, Step):
            if depends_on is not None:
                fn.depends_on = list(depends_on)
            if model is not None and fn.model is None:
                fn.model = model
            fn.name = name
            return self.add(fn)
        from agent_flow.steps import FunctionStep
        return self.add(FunctionStep(name=name, fn=fn, depends_on=depends_on, model=model))

    def steps(self) -> List[Step]:
        return [self._steps[n] for n in self._order]

    def get(self, name: str) -> Step:
        return self._steps[name]

    def topological_order(self) -> List[str]:
        """Kahn's algorithm; raises on cycles or missing deps."""
        indeg: Dict[str, int] = {n: 0 for n in self._steps}
        edges: Dict[str, List[str]] = {n: [] for n in self._steps}
        for name, step in self._steps.items():
            for dep in step.depends_on:
                if dep not in self._steps:
                    raise ValueError(f"Step {name!r} depends on unknown step {dep!r}")
                edges[dep].append(name)
                indeg[name] += 1
        queue = [n for n, d in indeg.items() if d == 0]
        order: List[str] = []
        while queue:
            current = queue.pop(0)
            order.append(current)
            for nxt in edges[current]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    queue.append(nxt)
        if len(order) != len(self._steps):
            raise ValueError("Cycle detected in flow DAG")
        return order

    def run(self, initial_input: Any = None) -> FlowRun:
        """Execute the DAG respecting dependencies. Returns a FlowRun."""
        order = self.topological_order()
        context: Dict[str, Any] = {
            "_input": initial_input,
            "_flow": self.name,
            "_results": {},
        }
        results: List[StepResult] = []
        run_started = time.time()
        run_id = uuid.uuid4().hex[:12]
        run_status = StepStatus.COMPLETED
        run_error: Optional[str] = None

        for name in order:
            step = self._steps[name]
            deps_failed = any(
                _result_for(results, d) is not None
                and _result_for(results, d).status in (StepStatus.FAILED, StepStatus.SKIPPED)
                for d in step.depends_on
            )
            result = StepResult(
                step_name=step.name,
                step_type=step.step_type,
                model=step.model,
            )
            if deps_failed:
                result.status = StepStatus.SKIPPED
                result.error = "Upstream dependency failed or was skipped"
                results.append(result)
                context["_results"][name] = result
                continue

            step_input = _build_step_input(step, context)
            result.input = step_input
            result.status = StepStatus.RUNNING
            result.started_at = time.time()
            t0 = time.perf_counter()
            try:
                output = step.run(context)
                result.output = output
                result.status = StepStatus.COMPLETED
                if isinstance(output, dict):
                    if "_tokens" in output:
                        result.tokens = int(output.get("_tokens") or 0)
                    if "_model" in output and not result.model:
                        result.model = output.get("_model")
                    if "_metadata" in output and isinstance(output["_metadata"], dict):
                        result.metadata.update(output["_metadata"])
                context[name] = output
            except Exception as exc:  # noqa: BLE001 - capture any step failure
                result.status = StepStatus.FAILED
                result.error = f"{type(exc).__name__}: {exc}"
                run_status = StepStatus.FAILED
                run_error = result.error
            finally:
                result.finished_at = time.time()
                result.duration_ms = (time.perf_counter() - t0) * 1000.0
                results.append(result)
                context["_results"][name] = result

        run_finished = time.time()
        return FlowRun(
            flow_name=self.name,
            run_id=run_id,
            started_at=run_started,
            finished_at=run_finished,
            duration_ms=(run_finished - run_started) * 1000.0,
            results=results,
            status=run_status,
            error=run_error,
        )

    def describe(self) -> List[Dict[str, Any]]:
        return [s.describe() for s in self.steps()]


def _build_step_input(step: Step, context: Dict[str, Any]) -> Any:
    """Collect upstream outputs keyed by dependency name; fall back to `_input`."""
    if not step.depends_on:
        return context.get("_input")
    if len(step.depends_on) == 1:
        return context.get(step.depends_on[0])
    return {dep: context.get(dep) for dep in step.depends_on}


def _result_for(results: List[StepResult], name: str) -> Optional[StepResult]:
    for r in results:
        if r.step_name == name:
            return r
    return None

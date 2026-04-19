"""Tests for core Flow execution + step types."""

import pytest

from agent_flow import (
    ConditionalStep,
    Flow,
    LLMStep,
    ParallelStep,
    StepStatus,
    TransformStep,
)


def test_flow_runs_linear_chain():
    flow = (
        Flow("linear")
        .step("a", lambda _: "hello")
        .step("b", lambda x: x + " world", depends_on=["a"])
        .step("c", lambda x: x.upper(), depends_on=["b"])
    )
    result = flow.run()
    assert result.status == StepStatus.COMPLETED
    assert [r.step_name for r in result.results] == ["a", "b", "c"]
    assert result.results[-1].output == "HELLO WORLD"
    assert all(r.duration_ms >= 0 for r in result.results)


def test_flow_detects_cycle():
    flow = Flow("cyclic")
    flow.step("a", lambda _: 1, depends_on=["b"])
    flow.step("b", lambda _: 2, depends_on=["a"])
    with pytest.raises(ValueError, match="Cycle"):
        flow.topological_order()


def test_flow_skips_downstream_on_failure():
    flow = Flow("failing")
    flow.step("a", lambda _: 1)
    flow.step("b", lambda _: (_ for _ in ()).throw(RuntimeError("boom")), depends_on=["a"])
    flow.step("c", lambda x: (x or 0) + 1, depends_on=["b"])
    result = flow.run()
    assert result.status == StepStatus.FAILED
    statuses = {r.step_name: r.status for r in result.results}
    assert statuses["a"] == StepStatus.COMPLETED
    assert statuses["b"] == StepStatus.FAILED
    assert statuses["c"] == StepStatus.SKIPPED


def test_llm_step_mock_provider():
    flow = Flow("llm").add(LLMStep("ask", prompt="{input}"))
    result = flow.run(initial_input="Summarize this please")
    out = result.results[0].output
    assert "mock-llm" in out["text"]
    assert result.results[0].tokens > 0
    assert result.results[0].model == "mock-llm"


def test_transform_step():
    flow = Flow("t").add(TransformStep("upper", transform=str.upper))
    result = flow.run(initial_input="hi")
    assert result.results[0].output == "HI"


def test_conditional_step_true_branch():
    inner = TransformStep("inner", transform=lambda x: "yes")
    flow = Flow("cond").add(
        ConditionalStep("branch", predicate=lambda x: bool(x), if_true=inner)
    )
    result = flow.run(initial_input="not-empty")
    out = result.results[0].output
    assert out["branch"] == "if_true"
    assert out["output"] == "yes"


def test_parallel_step_collects_branches():
    flow = Flow("par").add(
        ParallelStep(
            "fan",
            branches=[
                TransformStep("up", transform=lambda x: str(x).upper()),
                TransformStep("len", transform=lambda x: len(str(x))),
            ],
        )
    )
    result = flow.run(initial_input="abc")
    out = result.results[0].output
    assert out["results"]["up"] == "ABC"
    assert out["results"]["len"] == 3


def test_missing_dependency_raises():
    flow = Flow("x")
    flow.step("a", lambda _: 1, depends_on=["nope"])
    with pytest.raises(ValueError, match="unknown step"):
        flow.topological_order()


def test_duplicate_name_raises():
    flow = Flow("x").step("a", lambda _: 1)
    with pytest.raises(ValueError, match="Duplicate"):
        flow.step("a", lambda _: 2)

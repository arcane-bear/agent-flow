"""Demonstrates ParallelStep + ConditionalStep composed with LLMStep."""

from agent_flow import ConditionalStep, Flow, LLMStep, ParallelStep, TransformStep
from agent_flow.exporters import to_html


def _echo_provider(system: str, user: str) -> dict:
    return {"text": f"[demo] {user[:60]}", "tokens": len(user.split()), "model": "demo-lm"}


if __name__ == "__main__":
    flow = Flow("fan-out-demo")
    flow.add(LLMStep("draft", prompt="Draft on: {input}", provider=_echo_provider))
    flow.add(
        ParallelStep(
            "critique",
            depends_on=["draft"],
            branches=[
                LLMStep("style", prompt="Critique style: {input}", provider=_echo_provider),
                LLMStep("accuracy", prompt="Critique accuracy: {input}", provider=_echo_provider),
                LLMStep("tone", prompt="Critique tone: {input}", provider=_echo_provider),
            ],
        )
    )
    flow.add(
        ConditionalStep(
            "gate",
            depends_on=["critique"],
            predicate=lambda x: bool(x),
            if_true=TransformStep("keep", transform=lambda x: "approved"),
            if_false=TransformStep("reject", transform=lambda x: "rejected"),
        )
    )
    run = flow.run(initial_input="the future of code")
    with open("fanout.html", "w") as f:
        f.write(to_html(flow, run))
    print(f"Completed {run.status.value} in {run.duration_ms:.1f}ms, {run.total_tokens} tokens")
    print("Wrote fanout.html")

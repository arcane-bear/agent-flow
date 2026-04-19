"""Minimal agent-flow example: three chained functions."""

from agent_flow import Flow
from agent_flow.exporters import to_html, to_mermaid


def research(topic: str) -> dict:
    return {"text": f"Found 5 facts about {topic}.", "_tokens": 42, "_model": "mock-llm"}


def summarize(prev: dict) -> dict:
    return {"text": f"Summary: {prev['text']}", "_tokens": 31, "_model": "mock-llm"}


def format_md(prev: dict) -> str:
    return f"# Result\n\n{prev['text']}\n"


if __name__ == "__main__":
    flow = (
        Flow("research-pipeline")
        .step("research", research)
        .step("summarize", summarize, depends_on=["research"])
        .step("format", format_md, depends_on=["summarize"])
    )
    run = flow.run(initial_input="AI agent frameworks")
    print(to_mermaid(flow, run))
    with open("flow.html", "w") as f:
        f.write(to_html(flow, run))
    print("Wrote flow.html")

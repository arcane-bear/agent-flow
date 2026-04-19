# agent-flow

**Define, execute, and visualize multi-step AI agent workflows as a DAG.**

`agent-flow` is a tiny, dependency-light Python library for building prompt chains and agent pipelines. Compose typed steps (LLM calls, transforms, branches, fan-outs) into a DAG, run it, and get back a fully-instrumented trace — every step's input, output, duration, token count, and model — that you can export as a self-contained interactive HTML report, a Mermaid diagram, or JSON.

![agent-flow visualization](examples/screenshot.svg)

> The HTML export is a single file. Open it in any browser — no server, no build step. Click a step to inspect its input/output, drag to pan, pinch/wheel to zoom, read the Gantt-style timing bar at the bottom.

Part of the [Rapid Claw](https://rapidclaw.dev) open-source agent toolkit.

---

## Highlights

- **Fluent DSL** — chain steps together: `Flow().step("research", fn).step("summarize", fn).step("format", fn)`
- **YAML workflows** — same DAG, no Python required
- **Full observability** — every step logs input, output, duration, tokens, and model used
- **Built-in step types** — `LLMStep`, `TransformStep`, `ConditionalStep`, `ParallelStep`, `FunctionStep`
- **DAG engine** — topological execution with parallel fan-out, failure propagation, and cycle detection
- **Three exports** — interactive HTML (D3), Mermaid, JSON run logs
- **CLI** — `agent-flow run workflow.yaml` and `agent-flow viz run.json --output flow.html`
- **Provider-agnostic** — plug in Anthropic, OpenAI, a local model, or a mock. No SDK lock-in.
- **Zero heavy deps** — just `pyyaml` and `click`

---

## Install

```bash
pip install agent-flow
# or, from a clone:
pip install -e ".[dev]"
```

Python 3.9+.

---

## 60-second tour

### Python DSL

```python
from agent_flow import Flow
from agent_flow.exporters import to_html, to_mermaid

def research(topic):
    # call your LLM here; returning `_tokens` / `_model` lets agent-flow log them
    return {"text": f"Found 5 facts about {topic}.", "_tokens": 42, "_model": "claude-opus-4-7"}

def summarize(prev):
    return {"text": f"Summary: {prev['text']}", "_tokens": 31, "_model": "claude-opus-4-7"}

def format_md(prev):
    return f"# Result\n\n{prev['text']}\n"

flow = (
    Flow("research-pipeline")
    .step("research", research)
    .step("summarize", summarize, depends_on=["research"])
    .step("format", format_md, depends_on=["summarize"])
)

run = flow.run(initial_input="AI agent frameworks")

print(to_mermaid(flow, run))
open("flow.html", "w").write(to_html(flow, run))
```

### YAML workflow

```yaml
# research_pipeline.yaml
name: research-pipeline
steps:
  - name: research
    type: llm
    prompt: "Research the topic: {input}. Return 5 bullet points."
    model: claude-opus-4-7

  - name: extract
    type: transform
    transform: text_of
    depends_on: [research]

  - name: fan_out
    type: parallel
    depends_on: [extract]
    branches:
      - { name: summarize,  type: llm, prompt: "Summarize: {input}" }
      - { name: headlines,  type: llm, prompt: "Three headlines: {input}" }

  - name: quality_gate
    type: conditional
    predicate: has_text
    depends_on: [fan_out]
    if_true:
      name: format
      type: llm
      prompt: "Format as Markdown: {input}"
```

```bash
agent-flow run research_pipeline.yaml \
    --input "vector databases for long-context retrieval" \
    --html flow.html \
    -o run.json
```

Output:

```
→ Running flow 'research-pipeline' (4 steps)
  ● research       llm           0.0ms   17t
  ● extract        transform     0.0ms    0t
  ● fan_out        parallel      0.2ms   19t
  ● quality_gate   conditional   0.0ms    0t
✓ completed · 0.4ms total · 36 tokens
  wrote run log → run.json
  wrote visualization → flow.html
```

Open `flow.html` in a browser — every node is clickable, every input/output inspectable.

---

## The HTML visualization

The showcase piece. Self-contained, ~30 KB, no build step. What you get:

- **Color-coded DAG** with type pills (LLM / Transform / Conditional / Parallel / Function)
- **Status ring** on each node (green = ok, red = failed, grey = skipped, amber = running)
- **Duration bar** per node, scaled to the slowest step in the run
- **Gantt-style timeline** at the bottom with per-step offsets and durations
- **Inspection panel** — click any node to see its input, output, metadata, and error
- **Pan/zoom** via D3's `d3.zoom` — scroll to zoom, drag to pan
- **Dark theme** tuned for long reading sessions

```mermaid
flowchart TD
    research(["research<br/><i>mock-llm</i><br/>0ms · 17t"])
    extract["extract<br/>0ms · 0t"]
    fan_out[/"fan_out<br/>0ms · 19t"/]
    quality_gate{"quality_gate<br/>0ms · 0t"}
    research --> extract
    extract --> fan_out
    fan_out --> quality_gate
    classDef ok fill:#d1fadf,stroke:#12b76a,color:#054f31;
    class research ok
    class extract ok
    class fan_out ok
    class quality_gate ok
```

---

## Built-in step types

| Type | Purpose | Constructor |
|------|---------|-------------|
| `LLMStep` | Run a prompt against any LLM provider | `LLMStep(name, prompt, provider=..., system=..., model=...)` |
| `TransformStep` | Pure data transform (parse, filter, reformat) | `TransformStep(name, transform=fn)` |
| `ConditionalStep` | Branch on a predicate | `ConditionalStep(name, predicate, if_true=step, if_false=step)` |
| `ParallelStep` | Fan out to N steps, fan in to a dict | `ParallelStep(name, branches=[step, ...], max_workers=4)` |
| `FunctionStep` | Wrap any callable | `FunctionStep(name, fn=callable)` |

### Bring your own LLM

`LLMStep` takes a `provider` callable with a simple signature. No SDK dependency.

```python
from anthropic import Anthropic
client = Anthropic()

def anthropic_provider(system: str, user: str) -> dict:
    msg = client.messages.create(
        model="claude-opus-4-7",
        max_tokens=1024,
        system=system or None,
        messages=[{"role": "user", "content": user}],
    )
    return {
        "text": msg.content[0].text,
        "tokens": msg.usage.input_tokens + msg.usage.output_tokens,
        "model": msg.model,
    }

flow.add(LLMStep("draft", prompt="Write a tweet about {input}", provider=anthropic_provider))
```

A mock provider ships by default so examples and tests run offline.

---

## CLI

```
agent-flow run WORKFLOW.yaml        Execute a workflow. Emit JSON run log.
    --input TEXT                    Initial input threaded into entry steps.
    --output / -o PATH              Write run JSON here instead of stdout.
    --html PATH                     Also write an interactive HTML file.
    --mermaid PATH                  Also write a Mermaid diagram.
    --quiet                         Hide the progress tree.

agent-flow viz SOURCE --output OUT [--format html|mermaid|json]
    SOURCE can be a .yaml workflow (renders static DAG) or a .json run
    log from `agent-flow run` (renders a fully-instrumented visualization).

agent-flow list-steps WORKFLOW.yaml
    Print the DAG without executing.
```

---

## How execution works

1. `Flow.run()` computes a topological order of your steps (Kahn's algorithm — cycle detection raises).
2. Each step receives its *upstream output* as input. Single-dep steps get that output directly; multi-dep steps get `{dep_name: output, ...}`. Root steps get `initial_input`.
3. Each step runs, wall-clock timed with `time.perf_counter`. Tokens and model come from the step output if it returns `{"_tokens": ..., "_model": ...}`.
4. Failures propagate: downstream steps are marked `skipped` with the upstream error, and the whole run's status becomes `failed`. No retries — keep that policy in your own step if you want it.
5. `ParallelStep` uses a thread pool — fine for I/O-bound provider calls, useless for CPU-bound transforms (GIL).

---

## Examples

| File | What it shows |
|------|---------------|
| [examples/hello_world.py](examples/hello_world.py) | Minimal Python DSL with three chained functions |
| [examples/parallel_fanout.py](examples/parallel_fanout.py) | `ParallelStep` + `ConditionalStep` composed with `LLMStep` |
| [examples/research_pipeline.yaml](examples/research_pipeline.yaml) | The YAML workflow used throughout this README |
| [examples/research_pipeline.html](examples/research_pipeline.html) | Open locally for the full interactive viz |

---

## Development

```bash
pip install -e ".[dev]"
pytest                   # 21 tests, <1s
ruff check src tests
```

CI runs lint + tests across Python 3.9 – 3.12.

---

## Learn More

Learn more about [agent workflow orchestration](https://rapidclaw.dev/blog/langgraph-alternatives-easier-to-deploy) on the Rapid Claw blog.

See how [production agent infrastructure](https://rapidclaw.dev) handles multi-step pipelines at scale.

## License

MIT © arcane-bear. See [LICENSE](LICENSE).

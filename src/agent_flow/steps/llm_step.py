"""LLMStep — a provider-agnostic wrapper around an LLM call."""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional, Sequence

from agent_flow.core import Step

LLMCallable = Callable[[str, str], Dict[str, Any]]
"""Signature: `(system, user) -> {"text": str, "tokens": int, "model": str}`."""


class LLMStep(Step):
    """Generic LLM step. The caller supplies a `provider` callable that issues
    the actual API request. This keeps agent-flow dependency-free while still
    letting users plug in any backend (Anthropic, OpenAI, local, mock).

    The `prompt` template supports `{input}` and `{<dep_name>}` substitutions,
    which are filled from the step input / upstream outputs.
    """

    step_type = "llm"

    def __init__(
        self,
        name: str,
        prompt: str,
        provider: Optional[LLMCallable] = None,
        system: str = "",
        model: Optional[str] = None,
        depends_on: Optional[Sequence[str]] = None,
    ) -> None:
        super().__init__(name=name, depends_on=depends_on, model=model)
        self.prompt = prompt
        self.system = system
        self.provider = provider or _mock_provider

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        from agent_flow.core import _build_step_input
        step_input = _build_step_input(self, context)
        filled_prompt = _render_template(self.prompt, step_input, context)
        filled_system = _render_template(self.system, step_input, context)
        response = self.provider(filled_system, filled_prompt)
        text = response.get("text", "")
        tokens = int(response.get("tokens", 0))
        model = response.get("model") or self.model or "unknown"
        return {
            "text": text,
            "prompt": filled_prompt,
            "_tokens": tokens,
            "_model": model,
        }


def _render_template(template: str, step_input: Any, context: Dict[str, Any]) -> str:
    if not template:
        return template
    env = {"input": _stringify(step_input)}
    for key, value in context.items():
        if key.startswith("_"):
            continue
        env[key] = _stringify(value)
    try:
        return template.format(**env)
    except KeyError:
        return template


def _stringify(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict) and "text" in value:
        return str(value["text"])
    return str(value)


def _mock_provider(system: str, user: str) -> Dict[str, Any]:
    """Default provider: echoes input. Useful for tests and offline demos."""
    preview = user[:80].replace("\n", " ")
    return {
        "text": f"[mock-llm] {preview}",
        "tokens": max(1, len(user.split()) + len(system.split())),
        "model": "mock-llm",
    }

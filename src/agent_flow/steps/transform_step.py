"""TransformStep — pure data transformation."""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional, Sequence

from agent_flow.core import Step


class TransformStep(Step):
    """Apply a pure function to this step's input.

    Use for parsing, filtering, JSON-extraction, format conversion — anything
    that doesn't need an LLM or the full context.
    """

    step_type = "transform"

    def __init__(
        self,
        name: str,
        transform: Callable[[Any], Any],
        depends_on: Optional[Sequence[str]] = None,
    ) -> None:
        super().__init__(name=name, depends_on=depends_on)
        self.transform = transform

    def run(self, context: Dict[str, Any]) -> Any:
        from agent_flow.core import _build_step_input
        step_input = _build_step_input(self, context)
        return self.transform(step_input)

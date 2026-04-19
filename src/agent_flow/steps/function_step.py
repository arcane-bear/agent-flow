"""A simple step that wraps a Python callable."""

from __future__ import annotations

import inspect
from typing import Any, Callable, Dict, Optional, Sequence

from agent_flow.core import Step


class FunctionStep(Step):
    """Wrap a plain callable as a Step.

    The callable may accept zero, one, or two positional arguments. With one
    arg it receives the computed step input; with two it also receives the full
    context dict.
    """

    step_type = "function"

    def __init__(
        self,
        name: str,
        fn: Callable[..., Any],
        depends_on: Optional[Sequence[str]] = None,
        model: Optional[str] = None,
    ) -> None:
        super().__init__(name=name, depends_on=depends_on, model=model)
        self.fn = fn

    def run(self, context: Dict[str, Any]) -> Any:
        from agent_flow.core import _build_step_input
        step_input = _build_step_input(self, context)
        sig = inspect.signature(self.fn)
        params = [
            p for p in sig.parameters.values()
            if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
        ]
        if len(params) == 0:
            return self.fn()
        if len(params) == 1:
            return self.fn(step_input)
        return self.fn(step_input, context)

"""ConditionalStep — branch based on a predicate."""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional, Sequence

from agent_flow.core import Step


class ConditionalStep(Step):
    """Evaluate a predicate, then run one of two inner steps.

    The chosen branch executes inline and its output becomes this step's output.
    Both branches share the same context as the parent flow.
    """

    step_type = "conditional"

    def __init__(
        self,
        name: str,
        predicate: Callable[[Any], bool],
        if_true: Step,
        if_false: Optional[Step] = None,
        depends_on: Optional[Sequence[str]] = None,
    ) -> None:
        super().__init__(name=name, depends_on=depends_on)
        self.predicate = predicate
        self.if_true = if_true
        self.if_false = if_false

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        from agent_flow.core import _build_step_input
        step_input = _build_step_input(self, context)
        branch_taken = "if_true" if self.predicate(step_input) else "if_false"
        chosen = self.if_true if branch_taken == "if_true" else self.if_false
        if chosen is None:
            return {
                "branch": branch_taken,
                "output": None,
                "_metadata": {"branch": branch_taken},
            }
        output = chosen.run(context)
        return {
            "branch": branch_taken,
            "output": output,
            "_metadata": {"branch": branch_taken, "inner_step": chosen.name},
        }

    def describe(self) -> Dict[str, Any]:
        d = super().describe()
        d["branches"] = {
            "if_true": self.if_true.name if self.if_true else None,
            "if_false": self.if_false.name if self.if_false else None,
        }
        return d

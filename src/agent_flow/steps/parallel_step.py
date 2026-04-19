"""ParallelStep — fan out to several inner steps and collect their results."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional, Sequence

from agent_flow.core import Step


class ParallelStep(Step):
    """Run several inner steps concurrently on the same input.

    Returns a dict keyed by inner step name. Uses a thread pool, so providers
    that do I/O benefit; CPU-bound transforms won't parallelize past the GIL.
    """

    step_type = "parallel"

    def __init__(
        self,
        name: str,
        branches: Sequence[Step],
        max_workers: int = 4,
        depends_on: Optional[Sequence[str]] = None,
    ) -> None:
        super().__init__(name=name, depends_on=depends_on)
        self.branches: List[Step] = list(branches)
        self.max_workers = max_workers

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        def _run_one(step: Step) -> Any:
            return step.run(context)

        outputs: Dict[str, Any] = {}
        total_tokens = 0
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            futures = {pool.submit(_run_one, b): b for b in self.branches}
            for fut, branch in futures.items():
                result = fut.result()
                outputs[branch.name] = result
                if isinstance(result, dict) and "_tokens" in result:
                    total_tokens += int(result.get("_tokens") or 0)
        return {
            "results": outputs,
            "_tokens": total_tokens,
            "_metadata": {"branches": [b.name for b in self.branches]},
        }

    def describe(self) -> Dict[str, Any]:
        d = super().describe()
        d["branches"] = [b.name for b in self.branches]
        return d

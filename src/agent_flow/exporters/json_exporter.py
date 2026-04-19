"""Serialize a Flow (and optional FlowRun) to JSON."""

from __future__ import annotations

import json
from typing import Optional

from agent_flow.core import Flow, FlowRun


def to_json(flow: Flow, run: Optional[FlowRun] = None, indent: int = 2) -> str:
    payload = {
        "flow_name": flow.name,
        "steps": flow.describe(),
    }
    if run is not None:
        payload["run"] = run.to_dict(steps_definition=flow.describe())
    return json.dumps(payload, indent=indent, default=str)

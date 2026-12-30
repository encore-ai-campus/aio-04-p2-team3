"""Choose the next action from bounded, non-sensitive status codes."""
from __future__ import annotations

import json
import os
from typing import Literal

from pydantic import BaseModel, ConfigDict
from .prompt_history import CURRENT
from modules.runtime_settings import load_settings, model_for

# The model receives only fixed status codes, booleans and counts. No user text, facts or document data.
Action = Literal["laws", "assemble", "calculate", "explain", "finish"]


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Action
    reason_code: Literal["lookup", "retry", "calculate", "enough", "missing", "error"]


def choose_action(options: list[Action], *, law_status: Literal["none", "success", "empty", "missing_input", "error"],
                  has_plan: bool, reviewed: bool, retry_count: int, fallback: Action, client=None) -> Decision:
    """Constrained model choice with a deterministic fallback and an action allowlist."""
    if len(options) == 1:
        return Decision(action=options[0], reason_code="lookup" if options[0] == "laws" else "enough")
    load_settings()
    if not os.getenv("OPENAI_API_KEY") and client is None:
        return Decision(action=fallback, reason_code="retry" if fallback == "laws" else "enough")
    try:
        if client is None:
            from openai import OpenAI
            client = OpenAI(timeout=CURRENT["planner_timeout_s"], max_retries=0)
        result = client.responses.parse(
            model=model_for('M1_PLANNER_MODEL'),
            instructions=(
                "options에 있는 다음 action만 선택하세요. 법령 결과가 empty이고 재시도 가능하면 laws를 우선하세요. "
                "has_plan=true일 때 calculate를 선택할 수 있습니다. reviewed=false이면 계산 Tool은 부족한 승인·입력만 확인합니다. "
                "사유는 정해진 reason_code 하나만 반환하세요."
            ),
            input=json.dumps({"options": options, "law_status": law_status,
                              "has_plan": has_plan, "reviewed": reviewed, "retry_count": retry_count}),
            text_format=Decision, store=False,
        )
        decision = result.output_parsed
        if decision is not None and decision.action in options:
            return decision
    except Exception:
        pass
    return Decision(action=fallback, reason_code="retry" if fallback == "laws" else "enough")

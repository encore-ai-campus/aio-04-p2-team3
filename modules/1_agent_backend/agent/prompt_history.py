"""Versioned prompt and runtime settings used by privacy-safe traces and evals.

Add a new entry when changing wording or decision parameters; keep old entries
so an evaluation report can be compared with the settings that produced it.
"""

HISTORY = (
    {"version": "2026-12-13.1", "reason": "Initial bounded decision and sourced explanation settings",
     "planner_timeout_s": 4.0, "explanation_timeout_s": 10.0,
     "max_law_attempts": 2, "max_tool_steps": 8},
    {"version": "2026-12-14.1", "reason": "Contextual intent, OpenAI document extraction and grounded conversation answers",
     "planner_timeout_s": 4.0, "explanation_timeout_s": 30.0,
     "max_law_attempts": 2, "max_tool_steps": 8},
)

CURRENT = HISTORY[-1]

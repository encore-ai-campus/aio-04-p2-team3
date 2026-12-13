"""Failures and long conversations must remain bounded and source-safe."""
from importlib import import_module

workflow = import_module("1_agent_backend.agent.workflow")
guard = import_module("1_agent_backend.agent.citation_guard")
case_store = import_module("1_agent_backend.agent.case_store")


def test_step_override_cannot_remove_hard_limit(monkeypatch):
    monkeypatch.setenv("M1_MAX_TOOL_STEPS", "999")
    assert workflow._max_steps() == workflow.MAX_TOOL_STEPS


def test_failed_law_lookup_exits_without_assembling():
    response = {"summary_items": [], "missing_inputs": [], "status": "failed"}
    state = {"last_action": "laws", "law": None, "law_attempts": 1,
             "observations": [], "response": response, "tools": {}}
    assert workflow._decide(state)["next_action"] == "finish"


def test_citation_without_source_is_removed():
    result = {"status": "completed", "summary_items": [
        {"topic_id": 1, "description": "근로기준법 제99조에 따라 100만원입니다.", "law_refs": []}],
        "matched_issues": [{"issue_id": 1, "description": "old"}], "missing_inputs": []}
    guard.validate_response(result)
    assert result["status"] == "partial"
    assert "제99조" not in result["summary_items"][0]["description"]
    assert result["matched_issues"][0]["description"] == result["summary_items"][0]["description"]


def test_invalid_explanation_gets_one_bounded_correction(monkeypatch):
    calls = []
    ref = {"law": "근로기준법", "article": "제56조", "verified": "verified",
           "summary": "연장근로 가산", "url": "https://example.test/law"}
    response = {"status": "completed", "summary_items": [{
        "topic_id": 1, "description": "제99조가 적용됩니다.", "law_refs": [ref]}],
        "matched_issues": [{"issue_id": 1, "description": "제99조가 적용됩니다."}],
        "missing_inputs": [], "reference_guidance": []}

    def correct(items):
        calls.append(items)
        return {1: "제56조 기준을 확인해야 합니다."}

    # Rebuilding the user-facing answer requires the normal matching state;
    # verify the correction boundary at the validator level here.
    monkey_state = {"response": response, "explanation_generator": correct}
    monkeypatch.setattr(workflow, "_answer", lambda state: {"response": state["response"]})
    result = workflow._validate(monkey_state)["response"]
    assert len(calls) == 1
    assert result["correction_attempts"] == 1
    assert result["matched_issues"][0]["description"] == "제56조 기준을 확인해야 합니다."


def test_case_summary_stays_bounded_and_has_pending_slot(monkeypatch, tmp_path):
    monkeypatch.setenv("M1_CASE_DB", str(tmp_path / "cases.sqlite3"))
    case = case_store.new_case()
    case.active_issues = ["쟁점" * 80 for _ in range(20)]
    case.pending_question = import_module("1_agent_backend.agent.state").PendingQuestion(
        slot="hours", text="확인", asked_turn=1)
    state = {"case": case, "payload": {}, "response": {}}
    workflow._save_case(state)
    saved = case_store.SQLiteCaseRepository().load(case.thread_id)
    assert saved is not None
    assert len(saved.summary) <= 600
    assert "미해결 항목: hours" in saved.summary

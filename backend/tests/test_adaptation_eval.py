"""Offline checks with synthetic fixtures independent of the hand-labelled dataset."""
import json
import sys
from pathlib import Path

import pytest

from app import db, llm

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "eval"))
import run_adaptation_eval as evaluation  # noqa: E402


def sample():
    return evaluation.Scenario(
        id="unit", history=[True, True], expected_action="keep",
        planned_exercise=dict(exercise_id="Barbell_Squat", name="Barbell Squat", sets=1,
                              reps_min=5, reps_max=7, target_rpe=8, rest_sec=120, weight_kg=100),
        logged_sets=[dict(exercise_id="Barbell_Squat", set_no=1, reps=6, weight_kg=100, rpe=7)],
    )


@pytest.fixture
def cli(monkeypatch, tmp_path):
    items = [dict(sample().model_dump(), id=f"unit-{i}") for i in range(20)]
    path = tmp_path / "input.json"
    path.write_text(json.dumps(items), encoding="utf-8")
    monkeypatch.setattr(evaluation, "SCENARIOS", path)
    monkeypatch.setattr(evaluation, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(evaluation, "load_dotenv", lambda path: None)
    monkeypatch.setattr(sys, "argv", ["run_adaptation_eval.py", "--limit", "1"])
    return items


@pytest.mark.parametrize("bad_label", [None, "", "remove", "unknown"])
def test_all_labels_required_before_limit_or_mock(cli, monkeypatch, bad_label):
    cli[-1]["expected_action"] = bad_label
    evaluation.SCENARIOS.write_text(json.dumps(cli), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", sys.argv + ["--allow-mock"])
    monkeypatch.setattr(evaluation, "run_scenario", lambda s: pytest.fail("ran before labelling"))
    with pytest.raises(SystemExit, match="expected_action"):
        evaluation.main()
    assert not evaluation.RESULTS.exists()


def test_inconsistent_history_and_duplicate_ids_rejected(cli):
    cli[0]["history"] = [False]
    evaluation.SCENARIOS.write_text(json.dumps(cli), encoding="utf-8")
    with pytest.raises(ValueError, match="history"):
        evaluation.load_scenarios(evaluation.SCENARIOS)
    cli[0] = cli[1]
    evaluation.SCENARIOS.write_text(json.dumps(cli), encoding="utf-8")
    with pytest.raises(ValueError, match="unique"):
        evaluation.load_scenarios(evaluation.SCENARIOS)


def test_mock_requires_opt_in_and_marks_output(cli, monkeypatch, capsys):
    with pytest.raises(SystemExit, match="--allow-mock"):
        evaluation.main()
    monkeypatch.setattr(sys, "argv", sys.argv + ["--allow-mock"])
    evaluation.main()
    output, = evaluation.RESULTS.glob("adaptation_mock_*.json")
    saved = json.loads(output.read_text(encoding="utf-8"))
    assert saved["meta"]["llm_mode"] == "mock"
    assert len(saved["results"]) == 1
    assert "MOCK SMOKE TEST ONLY" in saved["summary"]
    assert "Accuracy vs" not in capsys.readouterr().out


def test_missing_real_config_stops_before_requests(cli, monkeypatch):
    monkeypatch.setenv("LLM_MODE", "real")
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    with pytest.raises(SystemExit, match="LLM_BASE_URL"):
        evaluation.main()
    assert not evaluation.RESULTS.exists()


@pytest.mark.parametrize(("action", "weight", "final", "clipped"), [
    ("increase", 125, 110, True), ("decrease", 70, 90, True), ("increase", 110, 110, False),
])
def test_raw_proposal_and_actual_clipping(monkeypatch, action, weight, final, clipped):
    raw = {"changes": [{"exercise_id": "Barbell_Squat", "action": action,
                        "new_weight_kg": weight, "reason": "Test."}]}
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: raw)
    row = evaluation.run_scenario(sample())
    assert row["raw_response"]["changes"][0]["new_weight_kg"] == weight
    assert row["applied_change"]["new_weight_kg"] == final
    assert row["adapter_action"] == action
    assert row["clipped"] is clipped
    assert row["llm_error"] is None


def test_history_is_shared_and_label_is_hidden(monkeypatch):
    def reply(system, user, **kwargs):
        assert "expected_action" not in user
        payload = json.loads(user)
        assert payload["this_week_logs"] == []
        assert payload["baseline_suggestions"][0]["action"] == "swap"
        return {"changes": []}

    monkeypatch.setattr(db, "connect", lambda: pytest.fail("used the training database"))
    monkeypatch.setattr(llm, "chat_json", reply)
    item = sample().model_copy(update={"logged_sets": [], "history": [True, False, False]})
    row = evaluation.run_scenario(item)
    assert row["baseline"]["action"] == "swap"
    assert row["rejected"] and row["adapter_action"] is None


@pytest.mark.parametrize("response", [
    llm.LLMError("HTTP 500"), llm.LLMOutputError("Invalid JSON"),
    {"changes": [{"exercise_id": "unknown", "action": "keep", "reason": "Test."}]},
])
def test_fallback_does_not_get_credit_for_a_correct_baseline(monkeypatch, response):
    def reply(*args, **kwargs):
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(llm, "chat_json", reply)
    row = evaluation.run_scenario(sample())
    assert row["applied_change"]["action"] == row["expected_action"]
    assert row["adapter_action"] is None
    if isinstance(response, Exception):
        assert row["llm_error"] == str(response) and not row["rejected"]
    else:
        assert row["rejected"] and row["raw_response"] == response
    assert not row["clipped"]
    table = evaluation.summarize([row])
    assert "| Accuracy vs expected_action | 100.0% (1/1) | 0.0% (0/1) |" in table
    assert "| keep | 1 | 0 |" in table
    assert "| LLM failures (including rejected proposals) | — | 1 |" in table

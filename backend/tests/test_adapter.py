import json
from copy import deepcopy

import pytest

from app import adapter, db, exercises, llm, rag
from app.schemas import Profile, WorkoutLog
from conftest import make_profile


BENCH = "Dumbbell_Bench_Press"
SQUAT = "Barbell_Squat"
FLY = "Dumbbell_Flyes"


def exercise(exercise_id=BENCH, weight=100.0, reps_max=12):
    return {
        "exercise_id": exercise_id, "name": exercises.get_by_id(exercise_id)["name"],
        "sets": 2, "reps_min": 8, "reps_max": reps_max, "target_rpe": 8,
        "rest_sec": 90, "weight_kg": weight,
    }


def program(*entries, user_id=1, program_id=10, week=1):
    return {
        "id": program_id, "user_id": user_id, "week_number": week,
        "days": [{"day_index": 1, "name": "Full Body", "focus": "full body", "exercises": list(entries)}],
    }


def workout(exercise_id=BENCH, *, program_id=10, user_id=1, weight=100, reps=12, rpe=8):
    return WorkoutLog(
        user_id=user_id, program_id=program_id, day_index=1, date="2026-12-14",
        sets=[{"exercise_id": exercise_id, "set_no": i, "reps": reps, "weight_kg": weight, "rpe": rpe}
              for i in (1, 2)],
    ).model_dump()


def recommendation(exercise_id=BENCH, action="increase", weight=None, replacement=None):
    return {
        "exercise_id": exercise_id, "action": action, "new_weight_kg": weight,
        "new_exercise_id": replacement, "reason": "Model recommendation.",
    }


@pytest.fixture
def profile():
    return Profile(**make_profile(days_per_week=2)).model_dump()


@pytest.mark.parametrize(("action", "requested", "expected"), [("increase", 125, 110), ("decrease", 75, 90)])
def test_weight_change_is_clipped_to_ten_percent(monkeypatch, profile, action, requested, expected):
    monkeypatch.setattr(llm, "chat_json",
                        lambda *a, **k: {"changes": [recommendation(action=action, weight=requested)]})
    original = program(exercise())
    before = deepcopy(original)
    result, changes = adapter.adapt(original, [], profile)
    assert original == before
    assert result["week_number"] == 2
    assert changes[0].action == action
    assert changes[0].new_weight_kg == expected
    assert result["days"][0]["exercises"][0]["weight_kg"] == expected
    assert "10%" in changes[0].reason


def test_unset_planned_weight_uses_logged_load_for_cap(monkeypatch, profile):
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: {"changes": [recommendation(weight=125)]})
    result, changes = adapter.adapt(program(exercise(weight=None)), [workout(weight=40)], profile)
    assert changes[0].new_weight_kg == 44.0
    assert result["days"][0]["exercises"][0]["weight_kg"] == 44.0


def test_unknown_source_uses_each_exercises_baseline_without_discarding_good_changes(monkeypatch, profile):
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: {"changes": [
        recommendation("unknown-source", weight=125),
        recommendation(SQUAT, weight=105),
    ]})
    result, changes = adapter.adapt(program(exercise(), exercise(SQUAT)), [workout()], profile)
    assert [item.exercise_id for item in changes] == [BENCH, SQUAT]
    assert [item.new_weight_kg for item in changes] == [102.5, 105]
    assert [entry["weight_kg"] for entry in result["days"][0]["exercises"]] == [102.5, 105]


@pytest.mark.parametrize("bad_answer", [None, "not JSON", {"changes": "not a list"}, {"wrong_key": []}])
def test_bad_response_uses_baseline(monkeypatch, profile, bad_answer):
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: bad_answer)
    result, changes = adapter.adapt(program(exercise()), [workout()], profile)
    assert result["generated_by"] == "fallback"
    assert changes[0].new_weight_kg == 102.5


def test_unparseable_json_uses_baseline(monkeypatch, profile):
    def invalid_json(*args, **kwargs):
        raise llm.LLMOutputError("Return one JSON object.")

    monkeypatch.setattr(llm, "chat_json", invalid_json)
    result, changes = adapter.adapt(program(exercise()), [workout()], profile)
    assert result["generated_by"] == "fallback"
    assert changes[0].new_weight_kg == 102.5


@pytest.mark.parametrize("weight", ["125", float("nan"), float("inf"), -1, 99])
def test_invalid_weight_proposal_uses_baseline(monkeypatch, profile, weight):
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: {"changes": [recommendation(weight=weight)]})
    _, changes = adapter.adapt(program(exercise()), [workout()], profile)
    assert changes[0].new_weight_kg == 102.5


def test_duplicate_proposals_use_baseline(monkeypatch, profile):
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: {"changes": [
        recommendation(weight=105), recommendation(weight=107),
    ]})
    _, changes = adapter.adapt(program(exercise()), [workout()], profile)
    assert changes[0].new_weight_kg == 102.5


@pytest.mark.parametrize(("replacement", "candidate_ids"), [
    ("unknown-replacement", [FLY]),
    (FLY, [BENCH]),
    (SQUAT, [SQUAT, FLY]),
])
def test_swap_requires_known_candidate_with_same_primary_muscle(monkeypatch, profile, replacement, candidate_ids):
    monkeypatch.setattr(rag, "retrieve_candidates", lambda _: [exercises.get_by_id(eid) for eid in candidate_ids])
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: {"changes": [
        recommendation(action="swap", replacement=replacement),
    ]})
    result, changes = adapter.adapt(program(exercise()), [workout()], profile)
    assert changes[0].action == "increase"
    assert changes[0].new_exercise_id is None
    assert result["days"][0]["exercises"][0]["exercise_id"] == BENCH


def test_swap_uses_catalog_name_and_drops_old_weight(monkeypatch, profile):
    monkeypatch.setattr(rag, "retrieve_candidates", lambda _: [exercises.get_by_id(FLY)])
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: {"changes": [
        recommendation(action="swap", replacement=FLY),
    ]})
    result, changes = adapter.adapt(program(exercise()), [], profile)
    assert changes[0].new_exercise_id == FLY
    assert result["days"][0]["exercises"][0] == exercise(FLY, weight=None) | {"notes": ""}


def test_fallback_applies_bodyweight_rep_progression(profile):
    current = program(exercise("Pushups", weight=None, reps_max=29))
    result, changes = adapter.adapt(current, [workout("Pushups", weight=0, reps=29)], profile)
    entry = result["days"][0]["exercises"][0]
    assert changes[0].action == "increase"
    assert changes[0].new_weight_kg is None
    assert (entry["reps_min"], entry["reps_max"], entry["weight_kg"]) == (9, 30, None)


def test_prompt_uses_baseline_and_current_logs_only(monkeypatch, profile):
    captured = {}

    def chat(system, user, *, mock):
        captured.update(json.loads(user))
        return mock()

    monkeypatch.setattr(llm, "chat_json", chat)
    profile["notes"] = "PRIVATE_MARKER"
    adapter.adapt(program(exercise()), [
        workout(program_id=9, reps=1),
        workout(user_id=99, reps=2),
        workout(),
    ], profile)
    assert "notes" not in captured["profile"]
    assert captured["current_program"]["week_number"] == 1
    assert len(captured["this_week_logs"]) == 1
    assert captured["this_week_logs"][0]["sets"][0]["reps"] == 12
    assert captured["baseline_suggestions"][0]["new_weight_kg"] == 102.5


def test_endpoint_saves_next_week_and_returns_changes(client, profile):
    user_id = client.post("/users", json=profile).json()["user_id"]
    saved = db.save_program(user_id, 1, program(exercise(), user_id=user_id))
    response = client.post("/workouts", json=workout(user_id=user_id, program_id=saved["id"]))
    assert response.status_code == 200

    result = client.post(f"/users/{user_id}/programs/adapt")
    assert result.status_code == 200
    body = result.json()
    assert body["program"]["week_number"] == 2
    assert body["program"]["id"] != saved["id"]
    assert body["changes"][0]["action"] == "increase"
    assert body["changes"][0]["new_weight_kg"] == 102.5
    assert db.get_program(saved["id"]) == saved
    assert client.get(f"/users/{user_id}/programs/current").json() == body["program"]


def test_two_unlogged_planned_weeks_enable_baseline_swap(client, monkeypatch, profile):
    monkeypatch.setattr(rag, "retrieve_candidates", lambda _: [exercises.get_by_id(FLY)])
    user_id = client.post("/users", json=profile).json()["user_id"]
    for week in (1, 2):
        db.save_program(user_id, week, program(exercise(), user_id=user_id, week=week))
    result = client.post(f"/users/{user_id}/programs/adapt")
    assert result.status_code == 200
    body = result.json()
    assert body["program"]["week_number"] == 3
    assert body["program"]["days"][0]["exercises"][0]["exercise_id"] == FLY
    assert body["changes"][0]["action"] == "swap"
    assert body["changes"][0]["new_exercise_id"] == FLY


def test_unplanned_week_does_not_count_as_a_miss(client, monkeypatch, profile):
    monkeypatch.setattr(rag, "retrieve_candidates", lambda _: [exercises.get_by_id(FLY)])
    user_id = client.post("/users", json=profile).json()["user_id"]
    for week, exercise_id in enumerate((BENCH, SQUAT, BENCH), start=1):
        db.save_program(user_id, week, program(exercise(exercise_id), user_id=user_id, week=week))
    result = client.post(f"/users/{user_id}/programs/adapt")
    assert result.status_code == 200
    assert result.json()["changes"][0]["action"] == "swap"


def test_logged_prior_week_prevents_baseline_swap(client, monkeypatch, profile):
    monkeypatch.setattr(rag, "retrieve_candidates", lambda _: [exercises.get_by_id(FLY)])
    user_id = client.post("/users", json=profile).json()["user_id"]
    first = db.save_program(user_id, 1, program(exercise(), user_id=user_id))
    db.save_program(user_id, 2, program(exercise(), user_id=user_id, week=2))
    assert client.post("/workouts", json=workout(user_id=user_id, program_id=first["id"])).status_code == 200
    result = client.post(f"/users/{user_id}/programs/adapt")
    assert result.status_code == 200
    assert result.json()["changes"][0]["action"] == "keep"


def test_red_flag_stops_before_model_and_preserves_saved_week(client, monkeypatch, profile):
    def unexpected(*args, **kwargs):
        pytest.fail("Red-flag profiles must stop before retrieval or an LLM call.")

    monkeypatch.setattr(rag, "retrieve_candidates", unexpected)
    monkeypatch.setattr(llm, "chat_json", unexpected)
    user_id = client.post("/users", json=profile | {"notes": "I have chest pain"}).json()["user_id"]
    saved = db.save_program(user_id, 1, program(exercise(), user_id=user_id))
    result = client.post(f"/users/{user_id}/programs/adapt")
    assert result.status_code == 200
    assert result.json()["program"]["id"] == saved["id"]
    assert result.json()["program"]["week_number"] == 1
    assert "doctor" in result.json()["changes"][0]["reason"].lower()
    assert db.get_current_program(user_id) == saved


def test_second_adapt_without_new_workout_is_refused(client, profile):
    user_id = client.post("/users", json=profile).json()["user_id"]
    saved = db.save_program(user_id, 1, program(exercise(), user_id=user_id))
    assert client.post("/workouts", json=workout(user_id=user_id, program_id=saved["id"])).status_code == 200

    first = client.post(f"/users/{user_id}/programs/adapt")
    assert first.status_code == 200
    assert first.json()["program"]["week_number"] == 2

    second = client.post(f"/users/{user_id}/programs/adapt")
    assert second.status_code == 409
    assert client.get(f"/users/{user_id}/programs/current").json()["week_number"] == 2


def test_adapt_again_after_logging_the_new_week(client, profile):
    user_id = client.post("/users", json=profile).json()["user_id"]
    saved = db.save_program(user_id, 1, program(exercise(), user_id=user_id))
    assert client.post("/workouts", json=workout(user_id=user_id, program_id=saved["id"])).status_code == 200
    week2 = client.post(f"/users/{user_id}/programs/adapt").json()["program"]

    assert client.post("/workouts", json=workout(user_id=user_id, program_id=week2["id"])).status_code == 200
    third = client.post(f"/users/{user_id}/programs/adapt")
    assert third.status_code == 200
    assert third.json()["program"]["week_number"] == 3


def test_list_programs_returns_all_weeks_without_storage_fields(client, profile):
    user_id = client.post("/users", json=profile).json()["user_id"]
    saved = db.save_program(user_id, 1, program(exercise(), user_id=user_id))
    assert client.post("/workouts", json=workout(user_id=user_id, program_id=saved["id"])).status_code == 200
    client.post(f"/users/{user_id}/programs/adapt")

    weeks = client.get(f"/users/{user_id}/programs").json()
    assert [w["week_number"] for w in weeks] == [1, 2]
    assert all("changes" not in w and "adapted_from_program_id" not in w for w in weeks)


def test_changes_endpoint_returns_changes_of_adapted_week(client, profile):
    user_id = client.post("/users", json=profile).json()["user_id"]
    saved = db.save_program(user_id, 1, program(exercise(), user_id=user_id))
    assert client.post("/workouts", json=workout(user_id=user_id, program_id=saved["id"])).status_code == 200
    week2 = client.post(f"/users/{user_id}/programs/adapt").json()["program"]

    changes = client.get(f"/users/{user_id}/programs/{week2['id']}/changes")
    assert changes.status_code == 200
    assert changes.json()[0]["action"] == "increase"
    assert client.get(f"/users/{user_id}/programs/{saved['id']}/changes").json() == []


def test_changes_of_another_users_program_are_not_found(client, profile):
    owner = client.post("/users", json=profile).json()["user_id"]
    other = client.post("/users", json=profile).json()["user_id"]
    saved = db.save_program(owner, 1, program(exercise(), user_id=owner))
    assert client.get(f"/users/{other}/programs/{saved['id']}/changes").status_code == 404


def test_logged_set_limits_reject_typos():
    from pydantic import ValidationError

    from app.schemas import LoggedSet

    base = dict(exercise_id="x", set_no=1, reps=8, weight_kg=20, rpe=8)
    assert LoggedSet(**(base | {"reps": 50, "weight_kg": 200})).reps == 50
    for bad in ({"reps": 51}, {"reps": -1}, {"weight_kg": 201}, {"weight_kg": -1}, {"rpe": 11}):
        with pytest.raises(ValidationError):
            LoggedSet(**(base | bad))

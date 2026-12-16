from copy import deepcopy
from unittest.mock import Mock

import pytest

from app import generator, llm
from app.generator import check_program, generate_program
from app.rag import retrieve_candidates
from app.schemas import Profile
from conftest import make_profile


def profile(**kw):
    return Profile(**make_profile(**kw)).model_dump()


@pytest.mark.parametrize("kw", [
    {},
    {"days_per_week": 2, "level": "beginner", "equipment": ["body only"]},
    {"days_per_week": 4, "goal": "strength", "injuries": ["lower_back"]},
    {"days_per_week": 5, "goal": "fat_loss", "injuries": ["knee", "shoulder"]},
    {"days_per_week": 6, "level": "advanced", "session_minutes": 90},
])
def test_mock_generation_is_valid(kw):
    p = profile(**kw)
    program, trace = generate_program(p, user_id=1)
    assert not program.get("refused")
    assert len(program["days"]) == p["days_per_week"]
    assert check_program(program, p, set(trace["candidate_ids"])) == []
    assert program["generated_by"] == "llm"  # mock LLM answered correctly on the first try


def test_red_flag_profile_is_refused():
    result, _ = generate_program(profile(notes="sharp pain in my knee since yesterday"), 1)
    assert result["refused"] is True


def test_hallucinated_exercise_triggers_retry(monkeypatch):
    p = profile()
    cands = retrieve_candidates(p)
    good = generator.fallback_raw(p, cands)
    bad = {"rationale": "x", "days": [{**d, "exercises": [{**d["exercises"][0], "exercise_id": "Magic_Muscle_Blaster"}] + d["exercises"][1:]}
                                       for d in good["days"]]}
    answers = iter([bad, good])
    prompts = []

    def fake_chat(system, user, mock=None, temperature=None):
        prompts.append(user)
        return next(answers)

    monkeypatch.setattr(llm, "chat_json", fake_chat)
    program, trace = generate_program(p, 1)
    assert program["generated_by"] == "llm_retry"
    assert "Magic_Muscle_Blaster" in trace["attempts"][0]["raw_ids"]
    assert "does not exist" in prompts[1]  # the retry prompt tells the model what was wrong


def test_garbage_twice_uses_fallback(monkeypatch):
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: {"days": "not a list"})
    p = profile()
    program, trace = generate_program(p, 1)
    assert program["generated_by"] == "fallback"
    assert len(trace["attempts"]) == 2
    assert check_program(program, p) == []


def test_llm_unreachable_uses_fallback(monkeypatch):
    def boom(*a, **k):
        raise llm.LLMError("network down")
    monkeypatch.setattr(llm, "chat_json", boom)
    program, trace = generate_program(profile(), 1)
    assert program["generated_by"] == "fallback"
    assert trace["llm_error"] == "network down"


def test_names_come_from_database_not_llm(monkeypatch):
    p = profile()
    raw = generator.fallback_raw(p, retrieve_candidates(p))
    for d in raw["days"]:
        for pe in d["exercises"]:
            pe["name"] = "Totally Different Name"
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: raw)
    program, _ = generate_program(p, 1)
    assert all(pe["name"] != "Totally Different Name" for d in program["days"] for pe in d["exercises"])


def test_parse_json_with_fences():
    assert llm._parse_json('Sure!\n```json\n{"a": 1}\n```') == {"a": 1}


def test_api_generate_and_current(client):
    uid = client.post("/users", json=make_profile(days_per_week=4)).json()["user_id"]
    r = client.post(f"/users/{uid}/programs/generate")
    assert r.status_code == 200
    body = r.json()
    assert body["id"] and body["week_number"] == 1 and len(body["days"]) == 4
    cur = client.get(f"/users/{uid}/programs/current").json()
    assert cur["id"] == body["id"]


def test_api_generate_refusal(client):
    uid = client.post("/users", json=make_profile(notes="I fainted at the gym last week")).json()["user_id"]
    body = client.post(f"/users/{uid}/programs/generate").json()
    assert body["refused"] is True


def test_api_placeholders_keep_contract(client):
    uid = client.post("/users", json=make_profile()).json()["user_id"]
    prog = client.post(f"/users/{uid}/programs/generate").json()
    ex_id = prog["days"][0]["exercises"][0]["exercise_id"]
    log = {"user_id": uid, "program_id": prog["id"], "day_index": 1, "date": "2026-12-14",
           "sets": [{"exercise_id": ex_id, "set_no": 1, "reps": 10, "weight_kg": 20, "rpe": 7}]}
    assert client.post("/workouts", json=log).status_code == 200
    assert len(client.get(f"/users/{uid}/workouts").json()) == 1
    adapt = client.post(f"/users/{uid}/programs/adapt").json()
    assert "program" in adapt and "changes" in adapt
    assert client.post("/coach/chat", json={"user_id": uid, "message": "hi"}).status_code == 200


def test_sparse_focus_refuses_without_model_or_save(client, monkeypatch):
    chat = Mock(side_effect=AssertionError("not enough push exercises"))
    monkeypatch.setattr(llm, "chat_json", chat)
    data = make_profile(level="beginner", days_per_week=6, equipment=["body only"],
                        injuries=["wrist", "elbow"])
    uid = client.post("/users", json=data).json()["user_id"]
    path = f"/users/{uid}/programs"
    assert client.post(f"{path}/generate").json()["refused"] is True
    assert client.get(f"{path}/current").status_code == 404
    chat.assert_not_called()


@pytest.mark.parametrize("bad", [{"days": None}, {"days": [{"exercises": None}]}, {"days": 2}])
def test_malformed_lists_can_be_corrected(monkeypatch, bad):
    p = profile()
    good = generator.fallback_raw(p, retrieve_candidates(p))
    monkeypatch.setattr(llm, "chat_json", Mock(side_effect=[bad, good]))
    result, trace = generate_program(p, 1)
    assert result["generated_by"] == "llm_retry"
    assert trace["attempts"][0]["raw_ids"] == []
    assert trace["attempts"][0]["errors"]


@pytest.mark.parametrize("problem", ["schema", "business rule"])
def test_invalid_backup_is_refused(monkeypatch, problem):
    p = profile()
    bad = generator.fallback_raw(p, retrieve_candidates(p))
    if problem == "schema":
        bad["days"][0]["exercises"][0]["sets"] = 99
    else:
        bad["days"][0]["exercises"][0]["exercise_id"] = "Invented"
    chat = Mock(side_effect=llm.LLMError("network down"))
    monkeypatch.setattr(llm, "chat_json", chat)
    monkeypatch.setattr(generator, "fallback_raw", lambda *_: bad)
    result, trace = generate_program(p, 1)
    assert result["refused"] and result["reason"]
    assert trace["llm_error"] == "network down"
    chat.assert_called_once()


@pytest.mark.parametrize("problem", ["wrong order", "unknown focus", "wrong muscle", "too short"])
def test_plan_must_match_each_day(monkeypatch, problem):
    p = profile()
    good = generator.fallback_raw(p, retrieve_candidates(p))
    bad = deepcopy(good)
    day = bad["days"][0]
    if problem == "wrong order":
        bad["days"].reverse()
    elif problem == "unknown focus":
        day["focus"] = "anything"
    elif problem == "wrong muscle":
        day["exercises"][0] = bad["days"][2]["exercises"][0]
    else:
        day["exercises"] = day["exercises"][:3]
    chat = Mock(side_effect=[bad, good])
    monkeypatch.setattr(llm, "chat_json", chat)
    result, trace = generate_program(p, 1)
    assert trace["attempts"][0]["errors"]
    assert check_program(result, p) == []
    if problem in ("wrong muscle", "too short"):
        # Counts and muscle groups are repaired from the same candidates, so no retry is needed.
        assert result["generated_by"] == "llm"
        assert trace["attempts"][0]["repaired_errors"] == []
        chat.assert_called_once()
    else:
        assert result["generated_by"] == "llm_retry"


def test_limited_equipment_uses_feasible_targets_in_prompt_and_backup(monkeypatch):
    p = profile(equipment=["body only"])
    chat = Mock(side_effect=llm.LLMError("offline"))
    monkeypatch.setattr(llm, "chat_json", chat)
    result, trace = generate_program(p, 1)
    assert result["generated_by"] == "fallback"
    assert [len(d["exercises"]) for d in result["days"]] == [6, 5, 6]
    prompt = chat.call_args.args[1].lower()
    assert "day 2: pull, 5 exercises" in prompt
    assert "partial" in prompt
    assert check_program(result, p, set(trace["candidate_ids"])) == []


@pytest.mark.parametrize("second_valid", [True, False])
def test_parse_error_uses_one_correction_attempt(monkeypatch, second_valid):
    p = profile()
    good = generator.fallback_raw(p, retrieve_candidates(p))
    error = llm.LLMOutputError("invalid JSON")
    chat = Mock(side_effect=[error, good if second_valid else error])
    monkeypatch.setattr(llm, "chat_json", chat)
    result, trace = generate_program(p, 1)
    assert result["generated_by"] == ("llm_retry" if second_valid else "fallback")
    assert len(trace["attempts"]) == chat.call_count == 2
    assert trace["attempts"][0]["raw_ids"] == []
    assert "JSON" in chat.call_args.args[1]
    assert trace["attempts"][0]["errors"][0] in chat.call_args.args[1]


def test_private_text_stays_out_of_prompts_trace_and_program(monkeypatch):
    p = profile(notes="PRIVATE_NOTE")
    good = generator.fallback_raw(p, retrieve_candidates(p))
    good["rationale"] = "PRIVATE_RATIONALE"
    good["days"][0]["name"] = "PRIVATE_TITLE"
    good["days"][0]["exercises"][0].update(notes="PRIVATE_TIP", weight_kg=999)
    bad = deepcopy(good)
    bad["days"][0]["exercises"][0]["sets"] = "PRIVATE_VALUE"
    chat = Mock(side_effect=[bad, good])
    monkeypatch.setattr(llm, "chat_json", chat)
    result, trace = generate_program(p, 1)
    assert result["generated_by"] == "llm_retry"
    for call in chat.call_args_list:
        assert "PRIVATE" not in call.args[1]
    assert "PRIVATE" not in str((trace, result))
    assert "sets" in chat.call_args.args[1]
    assert result["rationale"].count(generator.DISCLAIMER) == 1
    assert result["days"][0]["name"] == "Day 1 - Push"
    exercise = result["days"][0]["exercises"][0]
    assert exercise["notes"] == "" and exercise["weight_kg"] is None


def test_correction_does_not_echo_untrusted_ids_or_unbounded_errors(monkeypatch):
    p = profile()
    good = generator.fallback_raw(p, retrieve_candidates(p))
    bad = deepcopy(good)
    bad["days"][0]["exercises"] = [dict(bad["days"][0]["exercises"][0],
                                        exercise_id="PRIVATE_INSTRUCTION " * 100)] * 100
    chat = Mock(side_effect=[bad, good])
    monkeypatch.setattr(llm, "chat_json", chat)
    result, trace = generate_program(p, 1)
    assert result["generated_by"] == "llm_retry"
    first, second = [call.args[1] for call in chat.call_args_list]
    assert "PRIVATE" not in second
    assert "PRIVATE" not in str(trace)
    assert len(second) - len(first) < 1500


def test_local_safety_still_sees_notes_before_retrieval(monkeypatch):
    monkeypatch.setattr(generator, "retrieve_candidates", Mock(side_effect=AssertionError))
    result, _ = generate_program(profile(notes="chest pain"), 1)
    assert result["refused"] is True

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

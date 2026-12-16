import copy

import pytest

from app import generator
from app.rag import FOCUS_MUSCLES, repair_program, retrieve_candidates
from app.schemas import Profile
from conftest import make_profile

PROFILES = [
    {},
    {"days_per_week": 2, "level": "beginner", "equipment": ["body only"]},
    {"days_per_week": 4, "goal": "strength", "injuries": ["lower_back"]},
    {"days_per_week": 5, "goal": "fat_loss", "injuries": ["knee", "shoulder"]},
    {"days_per_week": 6, "level": "advanced", "session_minutes": 90},
]


def profile(**kw):
    return Profile(**make_profile(**kw)).model_dump()  # same normalisation as the API


def setup_plan(p):
    cands = retrieve_candidates(p)
    cand_ids = {c["id"] for c in cands}
    plan = generator._day_plan(p, cand_ids)
    rx = generator.prescription(p)
    return cands, cand_ids, plan, rx


@pytest.mark.parametrize("kw", PROFILES)
def test_repair_fixes_extra_exercises_and_extra_day(kw):
    p = profile(**kw)
    cands, cand_ids, plan, rx = setup_plan(p)
    raw = generator.fallback_raw(p, cands)
    spare = next(c["id"] for c in cands if c["id"] not in {pe["exercise_id"] for pe in raw["days"][0]["exercises"]})
    raw["days"][0]["exercises"].append({"exercise_id": spare, **rx})  # one exercise too many
    raw["days"].append({"focus": "full body", "exercises": []})          # one day too many
    program, errors = generator._to_program(repair_program(raw, p, cands, plan, rx), p, 1, "llm_retry", cand_ids)
    assert errors == []
    assert program is not None


@pytest.mark.parametrize("kw", PROFILES)
def test_repair_fills_missing_days_from_nothing(kw):
    p = profile(**kw)
    cands, cand_ids, plan, rx = setup_plan(p)
    for raw in ({}, {"days": "not a list"}, {"days": [None, "x"]}):
        program, errors = generator._to_program(repair_program(raw, p, cands, plan, rx), p, 1, "llm_retry", cand_ids)
        assert errors == [], raw
        assert program is not None


def test_repair_drops_wrong_muscle_and_fills_the_day():
    p = profile(days_per_week=3)  # push / pull / legs
    cands, cand_ids, plan, rx = setup_plan(p)
    legs_focus = plan[2][0]
    chest = next(c["id"] for c in cands if c["primaryMuscles"][:1] == ["chest"])
    raw = {"days": [{"focus": "push", "exercises": []},
                    {"focus": "pull", "exercises": []},
                    {"focus": legs_focus, "exercises": [{"exercise_id": chest, **rx}]}]}
    fixed = repair_program(raw, p, cands, plan, rx)
    ids = [pe["exercise_id"] for pe in fixed["days"][2]["exercises"]]
    assert chest not in ids
    assert all(get_muscle(i, cands) in FOCUS_MUSCLES[legs_focus] for i in ids)


def test_repair_never_uses_non_candidates_and_never_repeats():
    p = profile(days_per_week=5)
    cands, cand_ids, plan, rx = setup_plan(p)
    first = cands[0]["id"]
    raw = {"days": [{"focus": "push", "exercises": [
        {"exercise_id": "not-a-real-id", **rx},
        {"exercise_id": first, **rx},
        {"exercise_id": first, **rx},
    ]}]}
    fixed = repair_program(raw, p, cands, plan, rx)
    for day in fixed["days"]:
        ids = [pe["exercise_id"] for pe in day["exercises"]]
        assert len(ids) == len(set(ids))
        assert set(ids) <= cand_ids


def test_repair_does_not_change_its_input():
    p = profile(days_per_week=4)
    cands, cand_ids, plan, rx = setup_plan(p)
    raw = generator.fallback_raw(p, cands)
    raw["days"].append({"focus": "upper", "exercises": []})
    before = copy.deepcopy(raw)
    repair_program(raw, p, cands, plan, rx)
    assert raw == before


def get_muscle(ex_id, cands):
    return next(c["primaryMuscles"][0] for c in cands if c["id"] == ex_id)

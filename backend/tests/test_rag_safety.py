import pytest

from app.exercises import LEVEL_RANK, exists
from app.rag import retrieve_candidates, weekly_split
from app.safety import check_profile, find_red_flags, is_contraindicated
from app.schemas import Profile
from conftest import make_profile

INJURIES = ["shoulder", "knee", "lower_back", "wrist", "elbow", "hip", "ankle"]


def profile(**kw):
    return Profile(**make_profile(**kw)).model_dump()  # same normalisation as the API


@pytest.mark.parametrize("injury", INJURIES)
def test_candidates_respect_each_injury(injury):
    cands = retrieve_candidates(profile(injuries=[injury]))
    assert len(cands) >= 10
    assert not any(is_contraindicated(c, [injury]) for c in cands)


def test_candidates_only_use_owned_equipment():
    p = profile(equipment=["dumbbell"])  # becomes ["body only", "dumbbell"]
    cands = retrieve_candidates(p)
    assert cands
    assert {c["equipment"] for c in cands} <= {"body only", "dumbbell"}


def test_beginner_gets_no_harder_exercises():
    cands = retrieve_candidates(profile(level="beginner"))
    assert all(LEVEL_RANK[c["level"]] == 0 for c in cands)


def test_candidates_exist_and_are_unique():
    cands = retrieve_candidates(profile(days_per_week=5))
    ids = [c["id"] for c in cands]
    assert all(exists(i) for i in ids)
    assert len(ids) == len(set(ids)) <= 50


def test_shoulder_injury_excludes_upright_rows():
    # Regression: "Upright Cable Row" slipped through when the keyword was "upright row".
    cands = retrieve_candidates(profile(injuries=["shoulder"]))
    assert not any("upright" in c["name"].lower() for c in cands)


def test_split_sizes():
    for days in range(2, 7):
        assert len(weekly_split(days, "intermediate")) == days
    assert weekly_split(3, "beginner") == ["full body"] * 3


@pytest.mark.parametrize("notes", ["I get chest pain when running", "у меня головокружение", "broke my arm, fracture"])
def test_red_flags_refuse(notes):
    ok, reason = check_profile(profile(notes=notes))
    assert not ok and "doctor" in reason


@pytest.mark.parametrize("notes", ["", "I want bigger arms", "no chest pain, just tired after work", "I track my heart rate"])
def test_normal_notes_pass(notes):
    assert check_profile(profile(notes=notes))[0]
    assert find_red_flags(notes) == []

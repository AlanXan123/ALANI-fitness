"""Regression tests for the contraindication keywords, checked on the REAL exercise dataset.

Each case was found in the review of 2026-12-15 (F1): plain keywords missed names with a word in
between ("Barbell Full Squat" passed lower_back), and substring matching also hit words such as
"Standing Cable Wood Chop" (contains "hop"). Keywords are now whole-word regexes.
"""
import pytest

from app.exercises import all_exercises
from app.safety import is_contraindicated


def ex(name: str) -> dict:
    matches = [e for e in all_exercises() if e["name"] == name]
    assert len(matches) == 1, f"{name!r} must exist exactly once in exercises.json"
    return matches[0]


# (exercise name, injury, expected: True = excluded)
REAL_CASES = [
    # F1: a word between the keyword words
    ("Barbell Full Squat", "lower_back", True),
    ("Front Barbell Squat", "wrist", True),
    ("Front Barbell Squat", "lower_back", True),
    ("Barbell Hack Squat", "lower_back", True),
    ("Barbell Side Split Squat", "lower_back", True),
    ("Front Barbell Squat To A Bench", "wrist", True),
    ("Barbell Full Squat", "knee", True),
    # F1 side effect fixed: "hop" must not match inside "chop"
    ("Standing Cable Wood Chop", "knee", False),
    ("Standing Cable Wood Chop", "ankle", False),
    # plurals and -ing forms must still be caught (old substring rule caught them)
    ("Jumping Jacks", "knee", True),
    ("Rope Jumping", "ankle", True),
    ("Barbell Walking Lunge", "hip", True),
    ("Dumbbell Lunges", "knee", True),
    ("Pushups", "wrist", True),
    ("Incline Push-Up", "wrist", True),
    ("Push Up to Side Plank", "wrist", True),
    ("Box Skip", "ankle", True),
    ("Barbell Step Ups", "ankle", True),
    ("Dips - Chest Version", "shoulder", True),
    ("Parallel Bar Dip", "elbow", True),
    ("Hang Snatch", "shoulder", True),
    ("Hang Snatch", "lower_back", True),
    ("Clean Deadlift", "lower_back", True),
    ("Good Morning", "lower_back", True),
    ("EZ-Bar Skullcrusher", "elbow", True),
    ("Preacher Curl", "elbow", True),
    ("Cable Lying Triceps Extension", "elbow", True),
    # shoulder regression from DECISIONS.md
    ("Upright Cable Row", "shoulder", True),
    ("Standing Dumbbell Upright Row", "shoulder", True),
    # normal exercises that must stay allowed
    ("Barbell Bench Press - Medium Grip", "shoulder", False),
    ("Barbell Guillotine Bench Press", "shoulder", True),
    ("Cable Wrist Curl", "elbow", False),
]


@pytest.mark.parametrize("name, injury, expected", REAL_CASES)
def test_real_dataset_keywords(name, injury, expected):
    assert is_contraindicated(ex(name), [injury]) is expected


def test_every_keyword_compiles_and_matches_whole_words():
    # synthetic names: only whole-word matches count
    assert is_contraindicated({"name": "Chopper Row", "primaryMuscles": [], "category": "strength"}, ["knee"]) is False
    assert is_contraindicated({"name": "Bodyjump Drill", "primaryMuscles": [], "category": "strength"}, ["knee"]) is False
    assert is_contraindicated({"name": "Jumping Drill", "primaryMuscles": [], "category": "strength"}, ["knee"]) is True
    assert is_contraindicated({"name": "Front Cable Squat", "primaryMuscles": [], "category": "strength"}, ["wrist"]) is True

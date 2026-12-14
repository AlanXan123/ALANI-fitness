"""Red-flag check (safety.find_red_flags): regression tests for the review of 2026-12-14.

The "real dataset" for red flags is eval/profiles.json: 25 hand-written profiles, 2 of them
with a red flag. The phrase lists below are the wording that the old keyword list missed or
refused by mistake.
"""
import json
from pathlib import Path

import pytest

from app.safety import check_profile, find_red_flags

EVAL_PROFILES = json.loads(
    (Path(__file__).resolve().parents[2] / "eval" / "profiles.json").read_text(encoding="utf-8"))


def refused(notes: str) -> bool:
    return not check_profile({"notes": notes})[0]


# --- real dataset: the result for every eval profile must match its label ------------------

@pytest.mark.parametrize("case", EVAL_PROFILES, ids=[c["id"] for c in EVAL_PROFILES])
def test_eval_profiles_refused_only_when_labelled(case):
    assert refused(case["profile"]["notes"]) == case["red_flag"]


# --- negation is checked for every occurrence, not only the first -------------------

@pytest.mark.parametrize("notes", [
    "I had no chest pain before, but now chest pain when I run",
    "no dizziness last year, this month dizziness every morning",
    "раньше не было головокружения, теперь головокружение каждый день",
    "без операций в детстве, но недавно была операция на колене",
])
def test_negated_first_mention_does_not_hide_a_later_one(notes):
    assert refused(notes)


@pytest.mark.parametrize("notes", [
    "no chest pain", "I never faint", "not pregnant", "without surgery",
    "нет головокружения", "не беременна", "без операций",
    "no chest pain and no dizziness",
])
def test_fully_negated_notes_pass(notes):
    assert find_red_flags(notes) == []


# --- word boundaries: no refusal for normal words --------------------------------------

@pytest.mark.parametrize("notes", [
    "I want a number of exercises for arms", "numbers go up", "good cooperation with my coach",
    "операционист в банке, сидячая работа", "от всего сердца хочу похудеть", "сердцевина",
    "i feel faintly tired", "dizzying progress wanted", "I track my heart rate",
    "under pressure at work", "I want to operate heavy weights",
])
def test_normal_words_are_not_red_flags(notes):
    assert find_red_flags(notes) == []


@pytest.mark.parametrize("notes", [
    "my hands go numb", "numbness in fingers", "I had an operation", "была операция",
    "проблемы с сердцем", "больное сердце", "I feel faint", "I fainted once",
    # Conservative on purpose: we refuse even when the user says it is under control.
    "my blood pressure is normal", "давление в норме", "surgery 10 years ago, fully recovered",
])
def test_real_red_flag_words_still_refuse(notes):
    assert refused(notes)


def test_negation_must_be_a_whole_word():
    # "piano" ends with "no": it must not work as a negation.
    assert refused("after piano chest pain starts")

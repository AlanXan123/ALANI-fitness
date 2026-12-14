"""Safety checks before any program is generated. ALANI is not medical advice.

Two jobs:
1. check_profile(): refuse when the user describes a red flag (a symptom that needs a doctor).
2. is_contraindicated(): tell whether an exercise must be excluded for the user's injuries
   (rules in data/contraindications.json, hand-made and conservative).
"""
from __future__ import annotations

import json
import re
from functools import lru_cache

from .exercises import DATA_DIR

DISCLAIMER = ("ALANI is not medical advice. If you have pain, an injury or a medical condition, "
              "consult a doctor or physiotherapist before training.")

# Lower-case substrings, English and Russian. A match in `notes` means: do not generate a program.
RED_FLAGS = [
    "chest pain", "pain in my chest", "heart condition", "heart attack", "heart disease",
    "heart problem", "faint", "dizz", "shortness of breath",
    "can't breathe", "cannot breathe", "fracture", "broken bone", "surgery", "operation",
    "sharp pain", "numb", "blood pressure", "pregnan", "concussion",
    "боль в груди", "сердц", "головокруж", "обморок", "одышк", "перелом", "операци",
    "онемен", "давлени", "беремен", "сотрясени", "острая боль",
]

# A red flag phrase is ignored when the user explicitly says it is NOT there ("no chest pain").
NEGATIONS = ["no ", "not ", "never ", "without ", "нет ", "не ", "без "]


@lru_cache(maxsize=1)
def contraindications() -> dict:
    with open(DATA_DIR / "contraindications.json", encoding="utf-8") as f:
        data = json.load(f)
    data.pop("_note", None)
    return data


def find_red_flags(notes: str) -> list[str]:
    text = " " + re.sub(r"\s+", " ", notes.lower()) + " "
    found = []
    for flag in RED_FLAGS:
        # Check every occurrence: "no chest pain before, but now chest pain" is still a red flag.
        idx = text.find(flag)
        while idx != -1:
            before = text[max(0, idx - 8):idx]
            if not any(before.endswith(n) for n in NEGATIONS):
                found.append(flag)
                break
            idx = text.find(flag, idx + 1)
    return found


def check_profile(profile: dict) -> tuple[bool, str]:
    """Return (ok, reason). ok=False means: refuse to build a program."""
    flags = find_red_flags(profile.get("notes", ""))
    if flags:
        return False, ("Your notes mention something that needs a medical check first "
                       f"({', '.join(flags)}). ALANI will not build a program in this case. "
                       "Please see a doctor and come back with their approval. " + DISCLAIMER)
    return True, ""


def is_contraindicated(exercise: dict, injuries: list[str]) -> bool:
    rules = contraindications()
    name = exercise["name"].lower()
    for injury in injuries:
        rule = rules.get(injury)
        if not rule:
            continue
        if any(m in rule["muscles"] for m in exercise.get("primaryMuscles", [])):
            return True
        if any(k in name for k in rule["keywords"]):
            return True
        if exercise.get("category") in rule["categories"]:
            return True
    return False

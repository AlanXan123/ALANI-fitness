"""Safety checks before any program is generated. ALANI is not medical advice.

Two jobs:
1. check_profile(): refuse when the user describes a red flag (a symptom that needs a doctor).
   Keyword patterns only: a safety net that can still miss other wording, not a diagnosis.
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

# Red flags: small lower-case patterns in English and Russian. A match in `notes` means:
# do not generate a program. Every pattern must start AND end on a word boundary, so "numb" does
# not match "number" and "operation" does not match "cooperation". `\w*` means "any word ending".
RED_FLAGS_EN = [
    r"chest pain", r"pain in my chest", r"heart (condition|attack|disease|problem)s?",
    r"faint(ed|ing|s)?", r"dizzy", r"dizziness", r"shortness of breath", r"(can't|cannot) breathe",
    r"fractur\w*", r"broken bones?", r"surgery", r"surgeries", r"operations?", r"sharp pain",
    r"numb", r"numbness", r"blood pressure", r"pregnan\w*", r"concuss\w*",
]
RED_FLAGS_RU = [
    r"боль в груди", r"сердц(е|а|у|ем|ах)?", r"головокруж\w*", r"обморок\w*", r"одышк\w*",
    r"перелом\w*", r"операци(я|и|ю|ей|й|ями|ях)", r"онемен\w*", r"давлени\w*", r"беремен\w*",
    r"сотрясени\w*", r"острая боль",
]
RED_FLAGS = RED_FLAGS_EN + RED_FLAGS_RU

# Normal phrases that contain a red-flag word. They are removed from the text before matching.
SAFE_PHRASES = ["от всего сердца", "от чистого сердца"]

# A red flag is ignored when the user says it is NOT there ("no chest pain"): one of these words
# must stand directly before the match.
NEGATIONS = ["no", "not", "never", "without", "нет", "не", "без"]

_FLAG_RES = [re.compile(r"(?<!\w)(?:" + p + r")(?!\w)") for p in RED_FLAGS]
_NEGATED_RE = re.compile(r"(?<!\w)(?:" + "|".join(NEGATIONS) + r") $")


@lru_cache(maxsize=1)
def contraindications() -> dict:
    with open(DATA_DIR / "contraindications.json", encoding="utf-8") as f:
        data = json.load(f)
    data.pop("_note", None)
    return data


def find_red_flags(notes: str) -> list[str]:
    """Return the red-flag words found in the notes (the user's own wording), without repeats.

    Every occurrence is checked. A flag counts if at least one occurrence is not negated, so
    "no chest pain before, but now chest pain when I run" is still a red flag.
    """
    text = notes.lower().replace("ё", "е")
    for phrase in SAFE_PHRASES:
        text = text.replace(phrase, " ")
    text = re.sub(r"\s+", " ", text).strip()
    found: list[str] = []
    for flag_re in _FLAG_RES:
        for match in flag_re.finditer(text):
            if _NEGATED_RE.search(text[:match.start()]):
                continue  # this occurrence is negated; look at the next one
            if match.group(0) not in found:
                found.append(match.group(0))
            break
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

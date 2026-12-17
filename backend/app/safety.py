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

# Red flags: small lower-case patterns in English, Russian and Kazakh. A match in `notes` means:
# do not generate a program. Every pattern must start AND end on a word boundary, so "numb" does
# not match "number" and "operation" does not match "cooperation". `\w*` means "any word ending".
RED_FLAGS_EN = [
    # chest and heart
    r"chest pains?", r"pain in (my |the )?chest", r"chest (hurts|hurting|tightness|pressure|discomfort)",
    r"tight(ness)? in (my |the )?chest",
    r"heart (condition|attack|disease|problem|failure|murmur|palpitation)s?", r"palpitations?",
    r"arrhythmia", r"tachycardia", r"angina", r"stroke",
    # fainting and dizziness
    r"faint(ed|ing|s)?", r"pass(ed|ing)? out", r"black(ed|ing)? out", r"blackouts?",
    r"light-?headed\w*", r"dizzy", r"dizziness", r"dizy", r"vertigo", r"seizures?", r"epilep\w*",
    r"(lost|lose|losing) consciousness",
    # breathing
    r"short(ness)? of breath", r"(can't|cant|cannot|can not) breathe", r"hard to breathe",
    r"(trouble|difficulty) breathing", r"out of breath at rest",
    # fractures, surgery, fresh injuries
    r"fractur\w*", r"broken (bone|arm|leg|wrist|ankle|rib|foot|hand|finger|toe|collarbone)s?",
    r"broke my \w+", r"surgery", r"surgeries", r"surgical", r"operations?", r"operated",
    r"post-?op\w*", r"stitches", r"torn (acl|mcl|ligament|meniscus|tendon|muscle|rotator cuff)",
    r"herniat\w*", r"hernia", r"slipped disc", r"concuss\w*",
    # pain and nerves
    r"(sharp|severe|acute|unexplained|sudden|stabbing) pains?", r"numb", r"numbness", r"tingling",
    r"pins and needles",
    # blood pressure and pregnancy
    r"blood pressure", r"hypertension", r"high bp", r"pregnan\w*", r"expecting a (baby|child)",
    r"gave birth", r"postpartum", r"c-section",
]
RED_FLAGS_RU = [
    r"бол\w* в груд\w*", r"болит груд\w*", r"давит в груд\w*", r"тяжесть в груд\w*",
    r"сердц(е|а|у|ем|ах)?", r"сердечн\w*", r"инфаркт\w*", r"инсульт\w*", r"аритми\w*",
    r"тахикарди\w*", r"стенокарди\w*",
    r"головокруж\w*", r"кружится голова", r"голова кружится", r"обморок\w*", r"теря\w* сознание",
    r"потер\w* сознани\w*", r"эпилеп\w*", r"судорог\w*",
    r"одышк\w*", r"задыха\w*", r"не хватает воздуха", r"(трудно|тяжело) дышать",
    r"перелом\w*", r"сломал\w*", r"сломан\w*", r"трещин\w*", r"операци(я|и|ю|ей|й|ями|ях)",
    r"прооперир\w*", r"швы", r"швов", r"грыж\w*", r"сотрясени\w*",
    r"(остр|резк|сильн)\w+ бол\w*", r"онеме\w*", r"неме(ет|ют)", r"покалыва\w*",
    r"давлени\w*", r"гипертони\w*", r"беремен\w*", r"жду ребенка", r"я в положении", r"после родов",
]
# Kazakh phrases given by Kamil; the wording still has to be verified by a Kazakh speaker.
RED_FLAGS_KK = [r"кеуде ауырады", r"басым айналады", r"есімнен танып", r"сынық", r"жүкті"]
RED_FLAGS = RED_FLAGS_EN + RED_FLAGS_RU + RED_FLAGS_KK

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


@lru_cache(maxsize=None)
def _keyword_res(injury: str) -> tuple:
    # Each keyword is a regex. It must start on a word boundary and end on one, so "jump\w*"
    # matches "Jump" and "Jumping" but not "Bodyjump". "(\w+ )*" lets words sit in between.
    return tuple(re.compile(r"(?<!\w)(?:" + k + r")(?!\w)")
                 for k in contraindications()[injury]["keywords"])


def is_contraindicated(exercise: dict, injuries: list[str]) -> bool:
    rules = contraindications()
    name = exercise["name"].lower()
    for injury in injuries:
        rule = rules.get(injury)
        if not rule:
            continue
        if any(m in rule["muscles"] for m in exercise.get("primaryMuscles", [])):
            return True
        if any(r.search(name) for r in _keyword_res(injury)):
            return True
        if exercise.get("category") in rule["categories"]:
            return True
    return False

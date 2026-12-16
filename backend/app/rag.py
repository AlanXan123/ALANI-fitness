"""Retrieval step of RAG: choose candidate exercises from OUR database for one user.

The LLM later sees only these candidates and may only use their ids. Two steps:

A. Hard filters (rules, never broken): allowed category, equipment the user has,
   level not above the user's level, not contraindicated for the user's injuries.
B. TF-IDF ranking: for every muscle group that the weekly split needs, rank the
   filtered exercises by text similarity to a query built from the goal and that muscle,
   and keep the top few. Capping per muscle keeps the list balanced and diverse.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

from .exercises import LEVEL_RANK, USER_LEVEL_RANK, all_exercises
from .safety import is_contraindicated

ALLOWED_CATEGORIES = {"strength", "powerlifting"}
COMPOUND_BONUS = 0.05

# Which muscle groups each type of training day works.
FOCUS_MUSCLES = {
    "full body": ["quadriceps", "chest", "lats", "hamstrings", "shoulders", "middle back", "abdominals", "glutes"],
    "push": ["chest", "shoulders", "triceps"],
    "pull": ["lats", "middle back", "biceps", "traps"],
    "legs": ["quadriceps", "hamstrings", "glutes", "calves", "abdominals"],
    "upper": ["chest", "lats", "middle back", "shoulders", "biceps", "triceps"],
    "lower": ["quadriceps", "hamstrings", "glutes", "calves", "abdominals"],
}

GOAL_QUERY = {
    "strength": "compound barbell heavy press squat deadlift row strength powerlifting",
    "hypertrophy": "muscle dumbbell cable isolation curl fly raise extension press row",
    "general_fitness": "compound bodyweight dumbbell kettlebell functional press row squat",
    "fat_loss": "compound full body kettlebell bodyweight dumbbell squat swing row press",
}


def weekly_split(days_per_week: int, level: str) -> list[str]:
    """The focus of each training day. Beginners get full-body days (simplest to recover from)."""
    if level == "beginner" and days_per_week <= 3:
        return ["full body"] * days_per_week
    return {
        2: ["full body", "full body"],
        3: ["push", "pull", "legs"],
        4: ["upper", "lower", "upper", "lower"],
        5: ["push", "pull", "legs", "upper", "lower"],
        6: ["push", "pull", "legs", "push", "pull", "legs"],
    }[days_per_week]


def _doc(ex: dict) -> str:
    return " ".join([
        ex["name"], ex["name"],  # name counts twice: it is the most informative text
        " ".join(ex["primaryMuscles"]), ex.get("category", ""), ex.get("mechanic") or "",
        ex.get("equipment") or "", " ".join(ex.get("instructions", []))[:400],
    ])


@lru_cache(maxsize=1)
def _index():
    exercises = all_exercises()
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=1)
    matrix = vectorizer.fit_transform([_doc(e) for e in exercises])
    return exercises, vectorizer, matrix


def passes_filters(ex: dict, profile: dict) -> bool:
    if ex.get("category") not in ALLOWED_CATEGORIES:
        return False
    if ex.get("equipment", "body only") not in profile["equipment"]:
        return False
    if LEVEL_RANK.get(ex.get("level"), 2) > USER_LEVEL_RANK[profile["level"]]:
        return False
    return not is_contraindicated(ex, profile.get("injuries", []))


def retrieve_candidates(profile: dict, k: int = 50, per_muscle: int = 6) -> list[dict]:
    exercises, vectorizer, matrix = _index()
    mechanics = np.array([e.get("mechanic") or "" for e in exercises])
    allowed = [i for i, ex in enumerate(exercises) if passes_filters(ex, profile)]
    if not allowed:
        return []

    muscles: list[str] = []
    for focus in weekly_split(profile["days_per_week"], profile["level"]):
        for m in FOCUS_MUSCLES[focus]:
            if m not in muscles:
                muscles.append(m)

    # Share the k slots evenly between muscles so no muscle group is cut off at the end.
    per_muscle = min(per_muscle, max(3, k // max(1, len(muscles))))
    chosen: list[int] = []
    for muscle in muscles:
        pool = [i for i in allowed if exercises[i]["primaryMuscles"][:1] == [muscle]]
        if not pool:
            continue
        query = vectorizer.transform([f"{GOAL_QUERY[profile['goal']]} {muscle} {muscle}"])
        scores = linear_kernel(query, matrix[pool]).ravel()
        # Small bonus for compound (multi-joint) lifts: they are the base of any program.
        scores = scores + COMPOUND_BONUS * (mechanics[pool] == "compound")
        best = [pool[pos] for pos in scores.argsort()[::-1]]
        chosen.extend([i for i in best if i not in chosen][:per_muscle])
    return [exercises[i] for i in chosen[:k]]


def repair_program(raw: dict, profile: dict, candidates: list[dict],
                   plan: list[tuple[str, int]], rx: dict) -> dict:
    """Fix the mechanical mistakes a small model makes, using only the given candidates.

    For each planned day (focus, count), keep the model's exercises that are real
    candidates, pass the filters, match the focus muscles and are not repeated.
    Missing exercises are filled from the same candidates, compound lifts first.
    Extra exercises and extra days are dropped, and missing days are filled.
    The result is returned as new data; the input is not changed.
    """
    raw_days = raw.get("days") if isinstance(raw, dict) else None
    if not isinstance(raw_days, list):
        raw_days = []
    cand_by_id = {c["id"]: c for c in candidates}
    days = []
    for i, (focus, count) in enumerate(plan):
        src = raw_days[i] if i < len(raw_days) and isinstance(raw_days[i], dict) else {}
        src_exs = src.get("exercises") if isinstance(src.get("exercises"), list) else []
        muscles = FOCUS_MUSCLES[focus]
        kept: list[dict] = []
        used: set[str] = set()
        for pe in src_exs:
            if not isinstance(pe, dict):
                continue
            ex_id = pe.get("exercise_id")
            ex = cand_by_id.get(ex_id)
            if ex is None or ex_id in used:
                continue
            if not ex["primaryMuscles"] or ex["primaryMuscles"][0] not in muscles:
                continue
            if not passes_filters(ex, profile):
                continue
            kept.append(pe)
            used.add(ex_id)
        if len(kept) < count:
            pool = [c for c in candidates
                    if c["id"] not in used and c["primaryMuscles"][:1]
                    and c["primaryMuscles"][0] in muscles and passes_filters(c, profile)]
            pool.sort(key=lambda c: (c.get("mechanic") or "") != "compound")  # stable: compounds first
            for c in pool:
                if len(kept) >= count:
                    break
                kept.append({"exercise_id": c["id"], **rx})
                used.add(c["id"])
        days.append({"focus": focus, "exercises": kept[:count]})
    return {"days": days}

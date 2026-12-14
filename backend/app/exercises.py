"""Loads the verified exercise database (free-exercise-db, public domain) once."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Optional

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

LEVEL_RANK = {"beginner": 0, "intermediate": 1, "expert": 2}
USER_LEVEL_RANK = {"beginner": 0, "intermediate": 1, "advanced": 2}

UPPER_BODY = {"chest", "shoulders", "triceps", "biceps", "lats", "middle back", "traps", "forearms", "neck"}
LOWER_BODY = {"quadriceps", "hamstrings", "glutes", "calves", "adductors", "abductors", "lower back"}


@lru_cache(maxsize=1)
def all_exercises() -> tuple[dict, ...]:
    with open(DATA_DIR / "exercises.json", encoding="utf-8") as f:
        data = json.load(f)
    for ex in data:
        ex["equipment"] = ex.get("equipment") or "body only"  # a few entries have null
        ex.pop("images", None)  # image paths are not used by the app
    return tuple(data)


@lru_cache(maxsize=1)
def _by_id() -> dict[str, dict]:
    return {ex["id"]: ex for ex in all_exercises()}


def get_by_id(exercise_id: str) -> Optional[dict]:
    return _by_id().get(exercise_id)


def exists(exercise_id: str) -> bool:
    return exercise_id in _by_id()


def body_region(exercise: dict) -> str:
    """'upper' or 'lower' by the first primary muscle (used by Alan's baseline for +2.5/+5 kg)."""
    muscles = exercise.get("primaryMuscles") or []
    if muscles and muscles[0] in LOWER_BODY:
        return "lower"
    return "upper"


def search(q: str = "", equipment: Optional[str] = None, muscle: Optional[str] = None,
           limit: int = 20) -> list[dict]:
    q = q.lower().strip()
    out = []
    for ex in all_exercises():
        if q and q not in ex["name"].lower():
            continue
        if equipment and ex["equipment"] != equipment:
            continue
        if muscle and muscle not in ex["primaryMuscles"]:
            continue
        out.append(ex)
        if len(out) >= limit:
            break
    return out

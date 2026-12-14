"""Generation step of RAG: the LLM builds the weekly program from the retrieved candidates.

Flow of generate_program():
1. safety.check_profile  -> red flag? return a refusal, no program.
2. rag.retrieve_candidates -> ~50 allowed exercises.
3. LLM attempt 1 with the profile, the split and ONLY the candidates.
4. check_program() validates the answer (ids, day count, constraints...).
5. Invalid? LLM attempt 2 with the list of errors.
6. Still invalid, or the LLM is unreachable? A rule-based fallback program.
`generated_by` records which path produced the program ("llm", "llm_retry", "fallback").
"""
from __future__ import annotations

import json
from typing import Optional

from pydantic import ValidationError

from . import llm
from .exercises import exists, get_by_id
from .rag import FOCUS_MUSCLES, passes_filters, retrieve_candidates, weekly_split
from .safety import DISCLAIMER, check_profile
from .schemas import Program

GOAL_PARAMS = {
    "strength":        {"reps_min": 3,  "reps_max": 6,  "target_rpe": 8.0, "rest_sec": 180},
    "hypertrophy":     {"reps_min": 8,  "reps_max": 12, "target_rpe": 8.0, "rest_sec": 90},
    "general_fitness": {"reps_min": 8,  "reps_max": 15, "target_rpe": 7.0, "rest_sec": 75},
    "fat_loss":        {"reps_min": 10, "reps_max": 15, "target_rpe": 7.0, "rest_sec": 60},
}
SETS_BY_LEVEL = {"beginner": 3, "intermediate": 3, "advanced": 4}


def exercises_per_day(session_minutes: int) -> int:
    return max(4, min(7, session_minutes // 10))


def prescription(profile: dict) -> dict:
    return {"sets": SETS_BY_LEVEL[profile["level"]], **GOAL_PARAMS[profile["goal"]]}


# ---------------------------------------------------------------- validation

def check_program(program: dict, profile: dict, candidate_ids: Optional[set[str]] = None) -> list[str]:
    """Return a list of problems. Empty list = the program is safe to show."""
    errors: list[str] = []
    days = program.get("days", [])
    if len(days) != profile["days_per_week"]:
        errors.append(f"expected {profile['days_per_week']} days, got {len(days)}")
    for day in days:
        exs = day.get("exercises", [])
        label = f"day {day.get('day_index')}"
        if not 3 <= len(exs) <= 8:
            errors.append(f"{label}: needs 3-8 exercises, got {len(exs)}")
        seen = set()
        for pe in exs:
            ex_id = pe.get("exercise_id")
            if ex_id in seen:
                errors.append(f"{label}: exercise {ex_id} repeated")
            seen.add(ex_id)
            if not exists(ex_id):
                errors.append(f"{label}: exercise_id {ex_id!r} does not exist in the database")
                continue
            if candidate_ids is not None and ex_id not in candidate_ids:
                errors.append(f"{label}: exercise_id {ex_id!r} is not in the CANDIDATES list")
            if not passes_filters(get_by_id(ex_id), profile):
                errors.append(f"{label}: {ex_id} breaks the user's equipment, level or injury limits")
            if pe.get("reps_min", 0) > pe.get("reps_max", 0):
                errors.append(f"{label}: {ex_id} reps_min > reps_max")
    return errors


def _to_program(raw: dict, profile: dict, user_id: int, generated_by: str) -> tuple[Optional[dict], list[str]]:
    """Turn the LLM's JSON into a Program. Names always come from the database, never the LLM."""
    try:
        days = []
        for i, day in enumerate(raw.get("days", []), start=1):
            exs = []
            for pe in day.get("exercises", []):
                ex = get_by_id(str(pe.get("exercise_id")))
                exs.append({**pe, "exercise_id": str(pe.get("exercise_id")),
                            "name": ex["name"] if ex else "UNKNOWN", "weight_kg": None})
            days.append({"day_index": i, "name": day.get("name") or f"Day {i}",
                         "focus": day.get("focus", ""), "exercises": exs})
        program = Program(user_id=user_id, rationale=str(raw.get("rationale", "")),
                          generated_by=generated_by, days=days).model_dump()
    except (ValidationError, AttributeError, TypeError) as exc:
        return None, [f"output does not match the schema: {exc}"[:600]]
    return program, []


# ---------------------------------------------------------------- fallback (no LLM)

def fallback_raw(profile: dict, candidates: list[dict]) -> dict:
    """Rule-based program from the same candidates: round-robin over the day's muscle groups."""
    rx = prescription(profile)
    n = exercises_per_day(profile["session_minutes"])
    days = []
    for i, focus in enumerate(weekly_split(profile["days_per_week"], profile["level"]), start=1):
        by_muscle = {m: [c for c in candidates if c["primaryMuscles"][:1] == [m]] for m in FOCUS_MUSCLES[focus]}
        picked: list[dict] = []
        while len(picked) < n and any(by_muscle.values()):
            for m in FOCUS_MUSCLES[focus]:
                if by_muscle[m] and len(picked) < n:
                    picked.append(by_muscle[m].pop(0))
        days.append({"day_index": i, "name": f"Day {i} - {focus.title()}", "focus": focus,
                     "exercises": [{"exercise_id": c["id"], **rx, "notes": ""} for c in picked]})
    return {"rationale": f"Rule-based {len(days)}-day split built from the exercise database.",
            "days": days}


# ---------------------------------------------------------------- prompt

SYSTEM_PROMPT = (
    "You are ALANI, a careful strength coach. You write a safe weekly training program. "
    "You may ONLY use exercises from the CANDIDATES list, referenced by their exact id. "
    "Never invent an exercise or an id. Answer with ONE JSON object and nothing else."
)


def build_user_prompt(profile: dict, candidates: list[dict], errors: Optional[list[str]] = None) -> str:
    rx = prescription(profile)
    split = weekly_split(profile["days_per_week"], profile["level"])
    lines = [f"{c['id']} | {c['name']} | {c['primaryMuscles'][0]} | {c['equipment']} | {c.get('mechanic') or '-'}"
             for c in candidates]
    example = {"rationale": "2-3 sentences: why this split and these exercises fit the user",
               "days": [{"day_index": 1, "name": f"Day 1 - {split[0].title()}", "focus": split[0],
                         "exercises": [{"exercise_id": candidates[0]["id"], **rx,
                                        "notes": "one short tip"}]}]}
    parts = [
        "USER PROFILE:", json.dumps(profile, ensure_ascii=False),
        "",
        f"WEEKLY SPLIT (exactly {len(split)} days, in this order): {', '.join(split)}",
        f"Muscle groups per focus: {json.dumps({f: FOCUS_MUSCLES[f] for f in set(split)})}",
        "",
        "RULES:",
        f"- {exercises_per_day(profile['session_minutes'])} exercises per day; compound lifts first.",
        "- Every exercise of a day must train that day's muscle groups. No repeats inside a day.",
        f"- Default prescription for this goal and level: {json.dumps(rx)}. "
        "You may adjust sets (2-5) and reps for isolation exercises, keep reps_min <= reps_max.",
        "- Use only ids from CANDIDATES (they already respect equipment, level and injuries).",
        "",
        "CANDIDATES (id | name | primary muscle | equipment | mechanic):",
        *lines,
        "",
        "Answer with JSON in exactly this shape:",
        json.dumps(example),
    ]
    if errors:
        parts += ["", "Your previous answer was rejected. Fix ALL of these problems:", *[f"- {e}" for e in errors]]
    return "\n".join(parts)


# ---------------------------------------------------------------- main entry

def generate_program(profile: dict, user_id: int) -> tuple[dict, dict]:
    """Return (result, trace). result is a Program dict or {"refused": True, "reason": ...}.

    trace is for evaluation and logs: what the LLM returned on each attempt and why it was rejected.
    """
    trace: dict = {"attempts": [], "candidate_ids": [], "llm_error": None}
    ok, reason = check_profile(profile)
    if not ok:
        return {"refused": True, "reason": reason}, trace

    candidates = retrieve_candidates(profile)
    trace["candidate_ids"] = [c["id"] for c in candidates]
    if len(candidates) < 6:
        return {"refused": True,
                "reason": "Not enough safe exercises for this equipment and these injuries. "
                          "Add equipment (for example dumbbells) or talk to a physiotherapist."}, trace
    candidate_ids = set(trace["candidate_ids"])

    errors: Optional[list[str]] = None
    for attempt, label in enumerate(["llm", "llm_retry"]):
        try:
            raw = llm.chat_json(SYSTEM_PROMPT, build_user_prompt(profile, candidates, errors),
                                mock=lambda: fallback_raw(profile, candidates))
        except llm.LLMError as exc:
            trace["llm_error"] = str(exc)
            break
        program, errors = _to_program(raw, profile, user_id, label)
        if program is not None:
            errors = check_program(program, profile, candidate_ids)
        trace["attempts"].append({
            "raw_ids": [str(pe.get("exercise_id")) for d in raw.get("days", []) if isinstance(d, dict)
                        for pe in d.get("exercises", []) if isinstance(pe, dict)],
            "errors": errors,
        })
        if program is not None and not errors:
            program["rationale"] = (program["rationale"] + " " + DISCLAIMER).strip()
            return program, trace

    program, _ = _to_program(fallback_raw(profile, candidates), profile, user_id, "fallback")
    program["rationale"] += " " + DISCLAIMER
    return program, trace

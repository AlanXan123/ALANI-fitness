"""Generation step of RAG: the LLM builds the weekly program from the retrieved candidates.

Flow of generate_program():
1. safety.check_profile  -> red flag? return a refusal, no program.
2. rag.retrieve_candidates -> check there are enough choices for every focus.
3. LLM attempt 1 with training preferences, the split and ONLY the candidates.
4. check_program() validates the answer (ids, day count, constraints...).
5. Invalid? LLM attempt 2 with the list of errors.
6. Still invalid, or the LLM is unreachable? Validate a rule-based backup or refuse.
`generated_by` records which path produced the program ("llm", "llm_retry", "fallback").
"""
from __future__ import annotations

import json
import re
from typing import Optional

from pydantic import ValidationError

from . import llm
from .exercises import get_by_id
from .rag import FOCUS_MUSCLES, passes_filters, repair_program, retrieve_candidates, weekly_split
from .safety import DISCLAIMER, check_profile
from .schemas import Program

GOAL_PARAMS = {
    "strength":        {"reps_min": 3,  "reps_max": 6,  "target_rpe": 8.0, "rest_sec": 180},
    "hypertrophy":     {"reps_min": 8,  "reps_max": 12, "target_rpe": 8.0, "rest_sec": 90},
    "general_fitness": {"reps_min": 8,  "reps_max": 15, "target_rpe": 7.0, "rest_sec": 75},
    "fat_loss":        {"reps_min": 10, "reps_max": 15, "target_rpe": 7.0, "rest_sec": 60},
}
SETS_BY_LEVEL = {"beginner": 3, "intermediate": 3, "advanced": 4}
MIN_EXERCISES = 3
MAX_FEEDBACK_ERRORS = 8
# Errors that repair_program can fix: wrong number of days or exercises, wrong muscle group.
REPAIRABLE = re.compile(r"^(expected \d+ (days|exercises), got \d+|day \d+: expected \d+ exercises, got \d+"
                        r"|day \d+, exercise \d+: (primary muscle does not match|repeated exercise))")


def exercises_per_day(session_minutes: int) -> int:
    return max(4, min(7, session_minutes // 10))


def prescription(profile: dict) -> dict:
    return {"sets": SETS_BY_LEVEL[profile["level"]], **GOAL_PARAMS[profile["goal"]]}


def _day_plan(profile: dict, candidate_ids: set[str]) -> list[tuple[str, int]]:
    """Share the ordered split and feasible daily counts across prompt, checks and backup."""
    split = weekly_split(profile["days_per_week"], profile["level"])
    target = exercises_per_day(profile["session_minutes"])
    muscles = []
    for exercise_id in candidate_ids:
        ex = get_by_id(exercise_id)
        if ex and ex["primaryMuscles"] and passes_filters(ex, profile):
            muscles.append(ex["primaryMuscles"][0])
    return [(focus, min(target, sum(m in FOCUS_MUSCLES[focus] for m in muscles))) for focus in split]


# ---------------------------------------------------------------- validation

def check_program(program: dict, profile: dict, candidate_ids: Optional[set[str]] = None) -> list[str]:
    """Check a schema-validated program against the same plan used to prompt the model."""
    if candidate_ids is None:
        candidate_ids = {c["id"] for c in retrieve_candidates(profile)}
    plan = _day_plan(profile, candidate_ids)
    errors: list[str] = []
    days = program.get("days", [])
    if len(days) != len(plan):
        errors.append(f"expected {len(plan)} days, got {len(days)}")
    for i, (day, (focus, count)) in enumerate(zip(days, plan), start=1):
        exs = day.get("exercises", [])
        if day.get("focus") != focus:
            errors.append(f"day {i}: expected focus {focus}")
        if count < MIN_EXERCISES:
            errors.append(f"day {i}: fewer than {MIN_EXERCISES} eligible exercises for {focus}")
        elif len(exs) != count:
            errors.append(f"day {i}: expected {count} exercises, got {len(exs)}")
        seen = set()
        for j, pe in enumerate(exs, start=1):
            label = f"day {i}, exercise {j}"
            ex_id = pe.get("exercise_id")
            if ex_id in seen:
                errors.append(f"{label}: repeated exercise")
            seen.add(ex_id)
            ex = get_by_id(ex_id)
            if not ex:
                errors.append(f"{label}: exercise_id does not exist in the database")
                continue
            if ex_id not in candidate_ids:
                errors.append(f"{label}: exercise_id is not in the CANDIDATES list")
            if not passes_filters(ex, profile):
                errors.append(f"{label}: breaks equipment, level or injury limits")
            if not ex["primaryMuscles"] or ex["primaryMuscles"][0] not in FOCUS_MUSCLES[focus]:
                errors.append(f"{label}: primary muscle does not match {focus}")
            if pe.get("reps_min", 0) > pe.get("reps_max", 0):
                errors.append(f"{label}: reps_min > reps_max")
    return errors


def _to_program(raw: dict, profile: dict, user_id: int, generated_by: str,
                candidate_ids: set[str]) -> tuple[Optional[dict], list[str]]:
    """Use one validation path for both model answers and the rule-based backup."""
    try:
        days = []
        for i, day in enumerate(raw.get("days", []), start=1):
            focus = day.get("focus", "")
            exs = []
            for pe in day.get("exercises", []):
                ex = get_by_id(pe.get("exercise_id"))
                exs.append({**pe, "name": ex["name"] if ex else "UNKNOWN", "weight_kg": None, "notes": ""})
            days.append({"day_index": i, "name": f"Day {i} - {focus.title()}",
                         "focus": focus, "exercises": exs})
        program = Program(user_id=user_id, generated_by=generated_by, days=days).model_dump()
    except ValidationError as exc:
        # Pydantic's full exception includes the rejected model input.
        issues = exc.errors(include_input=False, include_context=False, include_url=False)
        return None, [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in issues[:MAX_FEEDBACK_ERRORS]]
    except (AttributeError, TypeError):
        return None, ["Each day and exercise must be an object in a JSON list with the required fields."]

    errors = check_program(program, profile, candidate_ids)
    if errors:
        return None, errors[:MAX_FEEDBACK_ERRORS]
    goal = profile["goal"].replace("_", " ")
    program["rationale"] = (f"This {len(days)}-day plan targets {goal}. "
                            f"Exercises match your equipment and experience level. {DISCLAIMER}")
    return program, []


def _raw_ids(raw: dict) -> list[str]:
    """Record ID-shaped proposals for evaluation, even when the rest of the reply is invalid."""
    ids = []
    days = raw.get("days") if isinstance(raw, dict) else None
    if not isinstance(days, list):
        return ids
    for day in days:
        exercises = day.get("exercises") if isinstance(day, dict) else None
        if not isinstance(exercises, list):
            continue
        for pe in exercises:
            if isinstance(pe, dict):
                value = pe.get("exercise_id")
                valid = isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value)
                ids.append(value if valid else "<invalid id>")
    return ids


# ---------------------------------------------------------------- fallback (no LLM)

def fallback_raw(profile: dict, candidates: list[dict]) -> dict:
    """Rule-based program from the same candidates: round-robin over the day's muscle groups."""
    rx = prescription(profile)
    plan = _day_plan(profile, {c["id"] for c in candidates})
    days = []
    for focus, n in plan:
        by_muscle = {m: list(dict.fromkeys(c["id"] for c in candidates if c["primaryMuscles"][:1] == [m]))
                     for m in FOCUS_MUSCLES[focus]}
        picked: list[str] = []
        while len(picked) < n and any(by_muscle.values()):
            for m in FOCUS_MUSCLES[focus]:
                if by_muscle[m] and len(picked) < n:
                    picked.append(by_muscle[m].pop(0))
        days.append({"focus": focus, "exercises": [{"exercise_id": eid, **rx} for eid in picked]})
    return {"days": days}


# ---------------------------------------------------------------- prompt

SYSTEM_PROMPT = (
    "You are ALANI, a careful strength coach. You write a safe weekly training program. "
    "You may ONLY use exercises from the CANDIDATES list, referenced by their exact id. "
    "Never invent an exercise or an id. Return structured workout data only, without advice or tips. "
    "Answer with ONE JSON object and nothing else."
)


def build_user_prompt(profile: dict, candidates: list[dict], errors: Optional[list[str]] = None) -> str:
    rx = prescription(profile)
    plan = _day_plan(profile, {c["id"] for c in candidates})
    # Free-text notes and injury details are handled by the local safety and retrieval rules.
    preferences = {key: profile[key] for key in ("goal", "level", "session_minutes")}
    lines = [f"{c['id']} | {c['name']} | {c['primaryMuscles'][0]} | {c['equipment']} | {c.get('mechanic') or '-'}"
             for c in candidates]
    first_focus = plan[0][0]
    first_id = next(c["id"] for c in candidates if c["primaryMuscles"][0] in FOCUS_MUSCLES[first_focus])
    example = {"days": [{"focus": first_focus, "exercises": [{"exercise_id": first_id, **rx}]}]}
    parts = [
        "TRAINING PREFERENCES:", json.dumps(preferences),
        "",
        f"WEEKLY SPLIT (exactly {len(plan)} days, in this order and with these counts):",
        *[f"Day {i}: {focus}, {count} exercises" for i, (focus, count) in enumerate(plan, 1)],
        f"Muscle groups per focus: {json.dumps({f: FOCUS_MUSCLES[f] for f, _ in plan})}",
        "",
        "REQUIRED:",
        "- Use exact CANDIDATES ids. The primary muscle must match the day's focus. No repeats within a day.",
        "- Use integer sets (1-6), integer reps (1-30, reps_min <= reps_max), "
        "target_rpe (5-10) and integer rest_sec (15-300).",
        "PREFERENCES:",
        "- Put compound exercises first. Prefer the defaults, adjusting sets and reps for isolation exercises.",
        f"- Defaults for this goal and level: {json.dumps(rx)}.",
        "",
        "CANDIDATES (id | name | primary muscle | equipment | mechanic):",
        *lines,
        "",
        "Partial JSON example showing one exercise only. Return every day and all required exercises:",
        json.dumps(example),
    ]
    if errors:
        parts += ["", "Your previous answer was rejected. Fix these problems:",
                  *[f"- {e}" for e in errors[:MAX_FEEDBACK_ERRORS]]]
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
    candidate_ids = set(trace["candidate_ids"])
    plan = _day_plan(profile, candidate_ids)
    if len(candidate_ids) < 6 or any(count < MIN_EXERCISES for _, count in plan):
        return {"refused": True,
                "reason": "Not enough eligible exercises to fill every training day with your current settings."}, trace

    errors: Optional[list[str]] = None
    for label in ("llm", "llm_retry"):
        try:
            raw = llm.chat_json(SYSTEM_PROMPT, build_user_prompt(profile, candidates, errors),
                                mock=lambda: fallback_raw(profile, candidates))
        except llm.LLMOutputError as exc:
            errors = [str(exc)]
            trace["attempts"].append({"raw_ids": [], "errors": errors})
            continue
        except llm.LLMError as exc:
            trace["llm_error"] = str(exc)
            break
        program, errors = _to_program(raw, profile, user_id, label, candidate_ids)
        attempt = {"raw_ids": _raw_ids(raw), "errors": errors}
        if program is None and all(REPAIRABLE.search(e) for e in errors):
            # Only counts and muscle groups are repaired, from the same candidates. Invented ids,
            # format problems and constraint breaks still go to the retry path.
            repaired = repair_program(raw, profile, candidates, plan, prescription(profile))
            program, errors = _to_program(repaired, profile, user_id, label, candidate_ids)
            attempt["repaired_errors"] = errors
        trace["attempts"].append(attempt)
        if program is not None:
            return program, trace

    program, errors = _to_program(fallback_raw(profile, candidates), profile, user_id, "fallback", candidate_ids)
    if program is None:
        trace["fallback_errors"] = errors
        return {"refused": True, "reason": "Unable to build a valid program with your current settings."}, trace
    return program, trace

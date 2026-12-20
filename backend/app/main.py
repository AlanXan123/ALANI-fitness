"""ALANI HTTP API. Every endpoint of docs/contract.md lives here.

Owners: Nurken — users, exercises, generate, current, workouts. Alan — adapt. Kamil — coach (TODO below).
Run: uvicorn app.main:app --reload --host 0.0.0.0   (from the backend/ folder)
"""
from __future__ import annotations

from dotenv import load_dotenv

load_dotenv()  # read ../.env or .env before anything uses the environment
load_dotenv("../.env")

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from . import coach as coach_chat
from . import db, llm
from .exercises import search
from .generator import generate_program
from .schemas import AdaptResponse, Change, CoachRequest, CoachResponse, Exercise, Profile, Program, WorkoutLog

@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()  # create tables if they do not exist
    yield


app = FastAPI(title="ALANI API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def _profile_or_404(user_id: int) -> dict:
    profile = db.get_user_profile(user_id)
    if profile is None:
        raise HTTPException(404, f"user {user_id} not found")
    return profile


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "llm_mode": llm.mode()}


@app.post("/users")
def create_user(profile: Profile) -> dict:
    return {"user_id": db.create_user(profile.model_dump())}


@app.get("/exercises", response_model=list[Exercise])
def list_exercises(q: str = "", equipment: Optional[str] = None, muscle: Optional[str] = None,
                   limit: int = 20) -> list[dict]:
    return search(q, equipment, muscle, min(max(limit, 1), 100))


@app.post("/users/{user_id}/programs/generate")
def generate(user_id: int) -> dict:
    """Returns a Program, or {"refused": true, "reason": "..."} when it is not safe to generate."""
    profile = _profile_or_404(user_id)
    result, _trace = generate_program(profile, user_id)
    if result.get("refused"):
        return result
    return db.save_program(user_id, 1, result)


@app.get("/users/{user_id}/programs/current")
def current_program(user_id: int) -> dict:
    _profile_or_404(user_id)
    program = db.get_current_program(user_id)
    if program is None:
        raise HTTPException(404, "no program yet: call /programs/generate first")
    return _public_program(program)


def _public_program(program: dict) -> dict:
    """Remove storage-only fields (not in docs/contract.md) before returning a program."""
    return {k: v for k, v in program.items() if k not in STORAGE_ONLY_FIELDS}


STORAGE_ONLY_FIELDS = {"adapted_from_program_id", "changes"}


@app.get("/users/{user_id}/programs", response_model=list[Program])
def list_programs(user_id: int) -> list[dict]:
    """Every week of the user, oldest first, so the app can switch between weeks."""
    _profile_or_404(user_id)
    return [_public_program(p) for p in db.list_programs(user_id)]


@app.get("/users/{user_id}/programs/{program_id}/changes", response_model=list[Change])
def program_changes(user_id: int, program_id: int) -> list[dict]:
    """Changes that produced this week (empty for a week that was generated, not adapted)."""
    _profile_or_404(user_id)
    program = db.get_program(program_id)
    if program is None or program.get("user_id") != user_id:
        raise HTTPException(404, "program not found for this user")
    return program.get("changes", [])


# ---------------------------------------------------------------------------
# Placeholders that already return valid contract shapes, so the mobile app can
# be built now. /workouts is Nurken's; /adapt is Alan's; /coach is Kamil's.
# Each owner replaces the body of their own endpoint.
# ---------------------------------------------------------------------------

@app.post("/workouts")
def log_workout(log: WorkoutLog) -> dict:
    _profile_or_404(log.user_id)
    program = db.get_program(log.program_id)
    if program is None:
        raise HTTPException(404, f"program {log.program_id} not found")
    if program["user_id"] != log.user_id:
        raise HTTPException(400, "this program belongs to another user")
    day = next((d for d in program["days"] if d["day_index"] == log.day_index), None)
    if day is None:
        raise HTTPException(400, f"day_index {log.day_index} is not a day of this program")
    allowed = {pe["exercise_id"] for pe in day["exercises"]}
    unknown = sorted({s.exercise_id for s in log.sets} - allowed)
    if unknown:
        raise HTTPException(400, f"exercises not in day {log.day_index}: {unknown}")
    return {"workout_id": db.save_workout(log.model_dump())}


@app.get("/users/{user_id}/workouts", response_model=list[WorkoutLog])
def list_workouts(user_id: int) -> list[dict]:
    _profile_or_404(user_id)
    return db.list_workouts(user_id)


@app.post("/users/{user_id}/programs/adapt", response_model=AdaptResponse)
def adapt(user_id: int) -> dict:
    from .adapter import adapt as build_adapted_program

    profile = _profile_or_404(user_id)
    program = db.get_current_program(user_id)
    if program is None:
        raise HTTPException(404, "no program yet")
    workouts = db.list_workouts(user_id)
    # A week that came from adaptation may only be adapted again after a workout was logged for it.
    # Otherwise the same logs would be applied again and again (weights drop by 10% per press).
    if program.get("adapted_from_program_id") is not None and not any(
        w["program_id"] == program["id"] for w in workouts
    ):
        raise HTTPException(409, "This week was already adapted. Log a workout for it before adapting again.")
    new_program, changes = build_adapted_program(program, workouts, profile)
    if new_program["week_number"] > program["week_number"]:
        new_program = db.save_program(
            user_id,
            new_program["week_number"],
            {
                **new_program,
                "adapted_from_program_id": program["id"],
                "changes": [c.model_dump() if hasattr(c, "model_dump") else c for c in changes],
            },
        )
    return {"program": _public_program(new_program), "changes": changes}


@app.post("/coach/chat", response_model=CoachResponse)
def coach(req: CoachRequest) -> dict:
    # Simple version (Kamil): one text answer about the current week. No tools, no program changes.
    _profile_or_404(req.user_id)
    return {"reply": coach_chat.reply(db.get_current_program(req.user_id), req.message), "actions": []}

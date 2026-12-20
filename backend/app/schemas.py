"""API contract: every request and response shape between backend and mobile.

Do not rename fields. Changes go through Nurken and DECISIONS.md (see AGENTS.md).
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

Goal = Literal["strength", "hypertrophy", "general_fitness", "fat_loss"]
Level = Literal["beginner", "intermediate", "advanced"]
Injury = Literal["shoulder", "knee", "lower_back", "wrist", "elbow", "hip", "ankle"]

# Values exactly as in free-exercise-db. "body only" is always available.
EQUIPMENT_VALUES = [
    "body only", "dumbbell", "barbell", "kettlebells", "cable", "machine",
    "bands", "e-z curl bar", "medicine ball", "exercise ball", "foam roll",
]


class Profile(BaseModel):
    goal: Goal
    level: Level
    days_per_week: int = Field(ge=2, le=6)
    session_minutes: int = Field(ge=30, le=120)
    equipment: list[str] = Field(default_factory=lambda: ["body only"])
    injuries: list[Injury] = Field(default_factory=list)
    notes: str = ""

    @field_validator("equipment")
    @classmethod
    def known_equipment(cls, value: list[str]) -> list[str]:
        unknown = [v for v in value if v not in EQUIPMENT_VALUES]
        if unknown:
            raise ValueError(f"unknown equipment: {unknown}; allowed: {EQUIPMENT_VALUES}")
        return sorted(set(value) | {"body only"})


class Exercise(BaseModel):
    id: str
    name: str
    level: str
    equipment: Optional[str] = None
    category: str
    mechanic: Optional[str] = None
    force: Optional[str] = None
    primaryMuscles: list[str]
    secondaryMuscles: list[str] = []
    instructions: list[str] = []


class PlannedExercise(BaseModel):
    exercise_id: str
    name: str
    sets: int = Field(ge=1, le=6)
    reps_min: int = Field(ge=1, le=30)
    reps_max: int = Field(ge=1, le=30)
    target_rpe: float = Field(ge=5, le=10)
    rest_sec: int = Field(ge=15, le=300)
    weight_kg: Optional[float] = None
    notes: str = ""


class Day(BaseModel):
    day_index: int
    name: str
    focus: str
    exercises: list[PlannedExercise]


class Program(BaseModel):
    id: Optional[int] = None
    user_id: int
    week_number: int = 1
    created_at: Optional[str] = None
    rationale: str = ""
    # "llm" | "llm_retry" | "fallback" — which path produced the program (added 2026-12-14, see DECISIONS.md)
    generated_by: str = "llm"
    days: list[Day]


class Refusal(BaseModel):
    refused: Literal[True] = True
    reason: str


class LoggedSet(BaseModel):
    exercise_id: str
    set_no: int = Field(ge=1)
    # Limits for a home or gym workout. A typo like 100 reps or 500 kg must not reach adaptation.
    reps: int = Field(ge=0, le=50)
    weight_kg: float = Field(ge=0, le=200)
    rpe: float = Field(ge=1, le=10)


class WorkoutLog(BaseModel):
    id: Optional[int] = None
    user_id: int
    program_id: int
    day_index: int
    date: str  # ISO date, e.g. "2026-12-14"
    sets: list[LoggedSet]


class Change(BaseModel):
    exercise_id: str
    action: Literal["increase", "keep", "decrease", "swap", "remove"]
    new_exercise_id: Optional[str] = None
    new_weight_kg: Optional[float] = None
    reason: str


class AdaptResponse(BaseModel):
    program: Program
    changes: list[Change]


class CoachRequest(BaseModel):
    user_id: int
    message: str = Field(min_length=1, max_length=500)


class CoachResponse(BaseModel):
    reply: str
    actions: list[Change] = []

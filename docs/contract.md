# ALANI API contract

Source of truth in code: `backend/app/schemas.py`. Base URL: `http://<host>:8000`.
Interactive docs when the backend runs: `http://localhost:8000/docs`.
Changes only through Nurken, with an entry in DECISIONS.md.

## Endpoints

| Method | Path | Body / query | Response | Owner |
| --- | --- | --- | --- | --- |
| GET | `/health` | — | `{status, llm_mode}` | Nurken |
| POST | `/users` | `Profile` | `{user_id}` | Nurken |
| GET | `/exercises` | `?q=&equipment=&muscle=&limit=` | `Exercise[]` | Nurken |
| POST | `/users/{id}/programs/generate` | — | `Program` or `{refused: true, reason}` | Nurken |
| GET | `/users/{id}/programs/current` | — | `Program` (404 if none) | Nurken |
| GET | `/users/{id}/programs` | — | `Program[]`, oldest week first | Nurken |
| GET | `/users/{id}/programs/{program_id}/changes` | — | `Change[]` that produced an adapted week (empty for a generated week; 404 if the program is not this user's) | Nurken |
| POST | `/workouts` | `WorkoutLog` | `{workout_id}` | Nurken |
| GET | `/users/{id}/workouts` | — | `WorkoutLog[]`, newest first | Nurken |
| POST | `/users/{id}/programs/adapt` | — | `{program: Program, changes: Change[]}` | Alan |
| POST | `/coach/chat` (stretch) | `{user_id, message (1-500 chars)}` | `{reply, actions: []}` | Kamil |

Errors: 404 `{detail}` for unknown user/program, 409 `{detail}` for adapt when the current week was already adapted and has no new workout log, 400 `{detail}` for a workout log that does not match
its program (program of another user, day_index not in the program, exercise_id not in that day),
422 for an invalid body (FastAPI default).
LLM calls can take 5-20 s: the app must show a loading state.

## Schemas

```
Profile
  goal: "strength" | "hypertrophy" | "general_fitness" | "fat_loss"
  level: "beginner" | "intermediate" | "advanced"
  days_per_week: 2..6
  session_minutes: 30..120
  equipment: string[]   values: "body only", "dumbbell", "barbell", "kettlebells", "cable",
                        "machine", "bands", "e-z curl bar", "medicine ball", "exercise ball",
                        "foam roll". "body only" is always added by the server.
  injuries: ("shoulder" | "knee" | "lower_back" | "wrist" | "elbow" | "hip" | "ankle")[]
  notes: string = ""

Program
  id, user_id, week_number, created_at (ISO), rationale: string,
  generated_by: "llm" | "llm_retry" | "fallback",
  days: Day[]
Day
  day_index (1-based), name, focus ("full body" | "push" | "pull" | "legs" | "upper" | "lower"),
  exercises: PlannedExercise[]
PlannedExercise
  exercise_id, name, sets (1-6), reps_min, reps_max (1-30), target_rpe (5-10),
  rest_sec (15-300), weight_kg: number | null (null = user chooses), notes

WorkoutLog
  id?, user_id, program_id, day_index, date ("YYYY-MM-DD"),
  sets: { exercise_id, set_no (>=1), reps (0-50), weight_kg (0-200), rpe (1-10) }[]

Change
  exercise_id, action: "increase" | "keep" | "decrease" | "swap" | "remove",
  new_exercise_id: string | null, new_weight_kg: number | null, reason: string

Exercise (from /exercises)
  id, name, level, equipment, category, mechanic, force, primaryMuscles[], secondaryMuscles[], instructions[]
```

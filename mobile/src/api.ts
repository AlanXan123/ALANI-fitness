import { t } from "./i18n";
// Types and API calls for the ALANI backend. Copied from docs/contract.md.
// Do not rename fields: the backend uses these exact names.

export type Goal = "strength" | "hypertrophy" | "general_fitness" | "fat_loss";
export type Level = "beginner" | "intermediate" | "advanced";
export type Injury = "shoulder" | "knee" | "lower_back" | "wrist" | "elbow" | "hip" | "ankle";

export type Profile = {
  goal: Goal;
  level: Level;
  days_per_week: number; // 2..6
  session_minutes: number; // 30..120
  equipment: string[];
  injuries: Injury[];
  notes: string;
};

export type Exercise = {
  id: string;
  name: string;
  level: string;
  equipment: string | null;
  category: string;
  mechanic: string | null;
  force: string | null;
  primaryMuscles: string[];
  secondaryMuscles: string[];
  instructions: string[];
};

export type PlannedExercise = {
  exercise_id: string;
  name: string;
  sets: number;
  reps_min: number;
  reps_max: number;
  target_rpe: number;
  rest_sec: number;
  weight_kg: number | null; // null = the user chooses
  notes: string;
};

export type Day = {
  day_index: number;
  name: string;
  focus: "full body" | "push" | "pull" | "legs" | "upper" | "lower";
  exercises: PlannedExercise[];
};

export type Program = {
  id: number;
  user_id: number;
  week_number: number;
  created_at: string;
  rationale: string;
  generated_by: "llm" | "llm_retry" | "fallback";
  days: Day[];
};

export type Refusal = { refused: true; reason: string };

export type LoggedSet = {
  exercise_id: string;
  set_no: number;
  reps: number;
  weight_kg: number;
  rpe: number;
};

export type WorkoutLog = {
  id?: number;
  user_id: number;
  program_id: number;
  day_index: number;
  date: string; // "YYYY-MM-DD"
  sets: LoggedSet[];
};

export type Change = {
  exercise_id: string;
  action: "increase" | "keep" | "decrease" | "swap" | "remove";
  new_exercise_id: string | null;
  new_weight_kg: number | null;
  reason: string;
};

export type AdaptResponse = { program: Program; changes: Change[] };
export type CoachRequest = { user_id: number; message: string };
export type CoachResponse = { reply: string; actions: Change[] };

// ---------------------------------------------------------------------------
// Errors
// ---------------------------------------------------------------------------

/** The backend answered with an error. status is the HTTP code (404, 400, 422 ...). */
export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

// ---------------------------------------------------------------------------
// Base URL and request helper
// ---------------------------------------------------------------------------

// Expo puts EXPO_PUBLIC_* values into the app when it is built, so the name must
// be written out in full like this (not built from a string).
const API_URL = (process.env.EXPO_PUBLIC_API_URL ?? "").replace(/\/$/, "");

// LLM calls can take 5-20 s (contract). Give up after 90 s so the app never waits forever.
const TIMEOUT_MS = 90_000;

function detailText(data: unknown, status: number): string {
  const detail = (data as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => (d as { msg?: string }).msg ?? "invalid value").join("; ");
  }
  return `${t("The backend returned an error")} (${t("status")} ${status}).`;
}

async function request<T>(path: string, method: "GET" | "POST" = "GET", body?: unknown): Promise<T> {
  if (!API_URL) {
    throw new ApiError(0, "EXPO_PUBLIC_API_URL is not set. Copy mobile/.env.example to mobile/.env and fill it in.");
  }

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  let response: Response;
  try {
    response = await fetch(API_URL + path, {
      method,
      headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
  } catch {
    if (controller.signal.aborted) {
      throw new ApiError(0, `${t("The backend did not answer within")} ${TIMEOUT_MS / 1000} ${t("seconds. Try again.")}`);
    }
    throw new ApiError(
      0,
      `${t("Cannot reach the ALANI backend at")} ${API_URL}. ${t("Check that it is running and that")} ` +
        t("EXPO_PUBLIC_API_URL is reachable from this device (on a phone, use your computer's Wi-Fi address)."),
    );
  } finally {
    clearTimeout(timer);
  }

  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(response.status, detailText(data, response.status));
  }
  return data as T;
}

/** True when generate returned a refusal instead of a program. */
export function isRefusal(value: Program | Refusal): value is Refusal {
  return (value as Refusal).refused === true;
}

// ---------------------------------------------------------------------------
// One function per endpoint in docs/contract.md
// ---------------------------------------------------------------------------

export function getHealth() {
  return request<{ status: string; llm_mode: string }>("/health");
}

export function createUser(profile: Profile) {
  return request<{ user_id: number }>("/users", "POST", profile);
}

export function listExercises(params: { q?: string; equipment?: string; muscle?: string; limit?: number } = {}) {
  const query = Object.entries(params)
    .filter(([, value]) => value !== undefined && value !== "")
    .map(([key, value]) => `${key}=${encodeURIComponent(String(value))}`)
    .join("&");
  return request<Exercise[]>("/exercises" + (query ? `?${query}` : ""));
}

export function generateProgram(userId: number) {
  return request<Program | Refusal>(`/users/${userId}/programs/generate`, "POST");
}

export function getCurrentProgram(userId: number) {
  return request<Program>(`/users/${userId}/programs/current`);
}

export function logWorkout(log: WorkoutLog) {
  return request<{ workout_id: number }>("/workouts", "POST", log);
}

export function listWorkouts(userId: number) {
  return request<WorkoutLog[]>(`/users/${userId}/workouts`);
}

export function adaptProgram(userId: number) {
  return request<AdaptResponse>(`/users/${userId}/programs/adapt`, "POST");
}

export function coachChat(req: CoachRequest) {
  return request<CoachResponse>("/coach/chat", "POST", req);
}

/** Every week of the user, oldest first. */
export function listPrograms(userId: number) {
  return request<Program[]>(`/users/${userId}/programs`);
}

/** The changes that produced an adapted week (empty for a generated week). */
export function getChanges(userId: number, programId: number) {
  return request<Change[]>(`/users/${userId}/programs/${programId}/changes`);
}

export function askCoach(userId: number, message: string) {
  return request<CoachResponse>("/coach/chat", "POST", { user_id: userId, message } satisfies CoachRequest);
}

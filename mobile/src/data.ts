import { t } from "./i18n";
// Loads the data that several screens need, so the error messages are the same everywhere.
import { ApiError, getCurrentProgram, listPrograms, type Program } from "./api";
import { loadActiveUserId } from "./storage";

// Returns the active user's id on this phone, or throws a message the user can read.
export async function requireUserId(): Promise<number> {
  const userId = await loadActiveUserId();
  if (userId === null) {
    throw new Error(t("No user on this device yet. Create one first."));
  }
  return userId;
}

export async function loadCurrentProgram(): Promise<Program> {
  const userId = await requireUserId();
  try {
    return await getCurrentProgram(userId);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) {
      throw new Error(t("No program yet. Fill in the form first."));
    }
    throw e;
  }
}

// All weeks of the active user, oldest first.
export async function loadWeeks(): Promise<{ userId: number; weeks: Program[] }> {
  const userId = await requireUserId();
  const weeks = await listPrograms(userId);
  if (weeks.length === 0) throw new Error(t("No program yet. Fill in the form first."));
  return { userId, weeks };
}

// Exercise id -> name, built from every week, so changes can show a name even for an old exercise.
export function exerciseNames(weeks: Program[]): Record<string, string> {
  const names: Record<string, string> = {};
  for (const week of weeks) {
    for (const day of week.days) {
      for (const ex of day.exercises) names[ex.exercise_id] = ex.name;
    }
  }
  return names;
}

export function nameOf(names: Record<string, string>, id: string | null | undefined): string {
  if (!id) return "";
  return names[id] ?? id;
}

export function errorMessage(e: unknown, fallback: string): string {
  return e instanceof Error ? e.message : fallback;
}

// Loads the data that several screens need, so the error messages are the same everywhere.
import { ApiError, getCurrentProgram, type Program } from "./api";
import { loadUserId } from "./storage";

// Returns the user's id from this device, or throws a message the user can read.
export async function requireUserId(): Promise<number> {
  const userId = await loadUserId();
  if (userId === null) {
    throw new Error("No user on this device yet. Fill in the form first.");
  }
  return userId;
}

export async function loadCurrentProgram(): Promise<Program> {
  const userId = await requireUserId();
  try {
    return await getCurrentProgram(userId);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) {
      throw new Error("No program yet. Fill in the form first.");
    }
    throw e;
  }
}

export function errorMessage(e: unknown, fallback: string): string {
  return e instanceof Error ? e.message : fallback;
}

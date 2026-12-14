// Choices shown on the onboarding screen. The values must match docs/contract.md exactly.
import type { Goal, Injury, Level } from "./api";

export const GOALS: { value: Goal; label: string }[] = [
  { value: "strength", label: "Strength" },
  { value: "hypertrophy", label: "Muscle growth" },
  { value: "general_fitness", label: "General fitness" },
  { value: "fat_loss", label: "Fat loss" },
];

export const LEVELS: { value: Level; label: string }[] = [
  { value: "beginner", label: "Beginner" },
  { value: "intermediate", label: "Intermediate" },
  { value: "advanced", label: "Advanced" },
];

export const DAYS_OPTIONS = [2, 3, 4, 5, 6];

// Same list as EQUIPMENT_VALUES in backend/app/schemas.py. "body only" is always on.
export const EQUIPMENT_OPTIONS = [
  "body only", "dumbbell", "barbell", "kettlebells", "cable", "machine",
  "bands", "e-z curl bar", "medicine ball", "exercise ball", "foam roll",
];

export const INJURY_OPTIONS: { value: Injury; label: string }[] = [
  { value: "shoulder", label: "Shoulder" },
  { value: "knee", label: "Knee" },
  { value: "lower_back", label: "Lower back" },
  { value: "wrist", label: "Wrist" },
  { value: "elbow", label: "Elbow" },
  { value: "hip", label: "Hip" },
  { value: "ankle", label: "Ankle" },
];

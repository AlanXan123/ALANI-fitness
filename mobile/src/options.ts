import { t } from "./i18n";
// Choices shown on the onboarding screen. The values must match docs/contract.md exactly.
import type { Goal, Injury, Level } from "./api";

export const GOALS: { value: Goal; label: string }[] = [
  { value: "strength", label: t("Strength") },
  { value: "hypertrophy", label: t("Muscle growth") },
  { value: "general_fitness", label: t("General fitness") },
  { value: "fat_loss", label: t("Fat loss") },
];

export const LEVELS: { value: Level; label: string }[] = [
  { value: "beginner", label: t("Beginner") },
  { value: "intermediate", label: t("Intermediate") },
  { value: "advanced", label: t("Advanced") },
];

export const DAYS_OPTIONS = [2, 3, 4, 5, 6];

// Same list as EQUIPMENT_VALUES in backend/app/schemas.py. "body only" is always on.
export const EQUIPMENT_OPTIONS = [
  "body only", "dumbbell", "barbell", "kettlebells", "cable", "machine",
  "bands", "e-z curl bar", "medicine ball", "exercise ball", "foam roll",
];

export const INJURY_OPTIONS: { value: Injury; label: string }[] = [
  { value: "shoulder", label: t("Shoulder") },
  { value: "knee", label: t("Knee") },
  { value: "lower_back", label: t("Lower back") },
  { value: "wrist", label: t("Wrist") },
  { value: "elbow", label: t("Elbow") },
  { value: "hip", label: t("Hip") },
  { value: "ankle", label: t("Ankle") },
];

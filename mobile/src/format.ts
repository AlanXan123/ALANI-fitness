// Small display helpers: icons for adaptation changes and today's date.
import type { Change } from "./api";

export const ACTION_ICON: Record<Change["action"], string> = {
  increase: "↑",
  keep: "=",
  decrease: "↓",
  swap: "⇄",
  remove: "✕",
};

// Today's date in the phone's local time as "YYYY-MM-DD" (the format the backend expects).
export function todayIso(): string {
  const d = new Date();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${month}-${day}`;
}

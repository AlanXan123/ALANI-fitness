"""Compare rule-based progression with the guarded LLM adapter on hand-labelled logs.

From the repository root, label all 20 expected_action fields before any run.
History contains planned weeks oldest first, including this week (true = logged).
    python eval/run_adaptation_eval.py
    python eval/run_adaptation_eval.py --limit 3
    python eval/run_adaptation_eval.py --allow-mock   # smoke test with LLM_MODE=mock

Each scenario evaluates one exercise. The model sees the baseline suggestion but
never the expected action. A fallback cannot earn credit for a failed LLM call.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Literal, get_args

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from dotenv import load_dotenv  # noqa: E402
from pydantic import BaseModel, Field, StrictBool  # noqa: E402

from app import adapter, baseline, exercises, llm  # noqa: E402
from app.schemas import LoggedSet, PlannedExercise, Profile  # noqa: E402

SCENARIOS = ROOT / "eval" / "log_scenarios.json"
RESULTS = ROOT / "eval" / "results"
Action = Literal["increase", "keep", "decrease", "swap"]
PROFILE = Profile(
    goal="hypertrophy", level="intermediate", days_per_week=4, session_minutes=60,
    equipment=["body only", "barbell", "dumbbell", "machine", "cable"],
).model_dump()


class Scenario(BaseModel, extra="forbid"):
    id: str = Field(min_length=1)
    planned_exercise: PlannedExercise
    logged_sets: list[LoggedSet]
    history: list[StrictBool] = Field(min_length=1)
    expected_action: Action


def load_scenarios(path: Path) -> list[Scenario]:
    """Validate the entire label set before applying --limit or calling either method."""
    items = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(items, list) or len(items) != 20:
        raise ValueError("Expected exactly 20 scenarios.")
    scenarios = [Scenario.model_validate(item, strict=True) for item in items]
    if len({s.id for s in scenarios}) != len(scenarios):
        raise ValueError("Scenario IDs must be unique.")
    for s in scenarios:
        plan = s.planned_exercise
        exercise = exercises.get_by_id(plan.exercise_id)
        if exercise is None or exercise["name"] != plan.name:
            raise ValueError(f"{s.id}: exercise ID and name must match the catalog.")
        if plan.reps_min > plan.reps_max or len(s.logged_sets) > plan.sets:
            raise ValueError(f"{s.id}: inconsistent rep range or set count.")
        if plan.weight_kg is not None and (plan.weight_kg < 0 or not math.isfinite(plan.weight_kg)):
            raise ValueError(f"{s.id}: invalid planned weight.")
        if s.history[-1] != bool(s.logged_sets):
            raise ValueError(f"{s.id}: final history entry must match this week's log.")
        for n, entry in enumerate(s.logged_sets, 1):
            if (entry.exercise_id != plan.exercise_id or entry.set_no != n
                    or not math.isfinite(entry.weight_kg)):
                raise ValueError(f"{s.id}: invalid logged set {n}.")
    return scenarios


def run_scenario(s: Scenario) -> dict:
    plan = s.planned_exercise
    rule = baseline.decide(plan, s.logged_sets, s.history)
    focus = exercises.body_region(exercises.get_by_id(plan.exercise_id))
    day_index = 1 if focus == "upper" else 2
    program = {
        "id": 1, "user_id": 1, "week_number": len(s.history),
        "days": [{"day_index": day_index, "name": focus.title(), "focus": focus,
                  "exercises": [plan.model_dump()]}],
    }
    logs = []
    if s.logged_sets:
        logs.append({"user_id": 1, "program_id": 1, "day_index": day_index, "date": date.today().isoformat(),
                     "sets": [entry.model_dump() for entry in s.logged_sets]})

    trace = {}
    updated, changes = adapter.adapt(
        program, logs, PROFILE, history={plan.exercise_id: s.history}, trace=trace,
    )
    change, = changes
    # With exactly one planned exercise, generated_by tells us whether its proposal was accepted.
    accepted = updated["generated_by"] == "llm"
    rejected = not accepted and trace["llm_error"] is None
    return {
        **s.model_dump(),
        "baseline": rule.model_dump(),
        "raw_response": trace["raw_response"],
        "llm_error": trace["llm_error"],
        "rejected": rejected,
        "clipped": plan.exercise_id in trace["clipped_ids"],
        "adapter_action": change.action if accepted else None,
        "applied_change": change.model_dump(),
        "new_program": updated,
    }


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.1f}% ({a}/{b})" if b else "n/a"


def summarize(rows: list[dict], *, mock: bool = False) -> str:
    expected = [r["expected_action"] for r in rows]
    rules = [r["baseline"]["action"] for r in rows]
    predictions = [r["adapter_action"] for r in rows]

    def accuracy(actions: list) -> str:
        correct = sum(a == label for a, label in zip(actions, expected, strict=True))
        return pct(correct, len(rows))

    lines = ["| Metric | Baseline | Guarded adapter |", "| --- | --- | --- |"]
    if not mock:
        lines.append(f"| Accuracy vs expected_action | {accuracy(rules)} | {accuracy(predictions)} |")
    for action in get_args(Action):
        lines.append(f"| {action} | {rules.count(action)} | {predictions.count(action)} |")
    lines.append(f"| Unsafe weight proposals clipped | — | {sum(r['clipped'] for r in rows)} |")
    lines.append(f"| LLM failures (including rejected proposals) | — | {predictions.count(None)} |")
    lines.append(f"| Of which rejected by validation | — | {sum(r['rejected'] for r in rows)} |")
    if mock:
        return "MOCK SMOKE TEST ONLY. No model accuracy measured.\n\n" + "\n".join(lines)
    return "\n".join(lines) + "\n\nFailed proposals count as incorrect. Action counts exclude fallbacks."


def main() -> None:
    load_dotenv(ROOT / ".env")
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="only the first N labelled scenarios")
    ap.add_argument("--allow-mock", action="store_true", help="allow a smoke test in LLM_MODE=mock")
    args = ap.parse_args()
    if args.limit < 0:
        ap.error("--limit must be nonnegative.")
    try:
        items = load_scenarios(SCENARIOS)
    except (ValueError, OSError) as exc:
        sys.exit(f"Check the scenarios and hand-label every expected_action before running.\n{exc}")
    if args.limit:
        items = items[:args.limit]

    mode = llm.mode()
    if mode == "mock":
        if not args.allow_mock:
            sys.exit("Set LLM_MODE=real for evaluation or pass --allow-mock for a smoke test only.")
    elif mode != "real" or not all(os.getenv(k, "").strip() for k in ("LLM_MODEL", "LLM_BASE_URL")):
        sys.exit("Configure LLM_MODE=real, LLM_MODEL and LLM_BASE_URL in .env.")

    rows = []
    for n, item in enumerate(items, 1):
        print(f"[{n}/{len(items)}] {item.id}", flush=True)
        rows.append(run_scenario(item))

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    meta = {"timestamp": stamp, "llm_mode": mode, "scenarios": len(rows), "profile": PROFILE,
            "model": os.getenv("LLM_MODEL") if mode == "real" else None,
            "temperature": os.getenv("LLM_TEMPERATURE", "0.2") if mode == "real" else None}
    summary = summarize(rows, mock=mode == "mock")
    RESULTS.mkdir(parents=True, exist_ok=True)
    prefix = "adaptation_mock" if mode == "mock" else "adaptation"
    out = RESULTS / f"{prefix}_{stamp}.json"
    out.write_text(json.dumps({"meta": meta, "results": rows, "summary": summary},
                              indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved {out}")
    print(f"Model: {meta['model'] or 'mock'} ({mode}), {len(rows)} scenarios\n")
    print(summary)


if __name__ == "__main__":
    main()

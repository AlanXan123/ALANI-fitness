"""Evaluation of program generation: ALANI with RAG vs the same LLM without RAG.

Usage (from the repository root, with a real LLM configured in .env):
    python eval/run_generation_eval.py                 # both modes, all 25 profiles
    python eval/run_generation_eval.py --limit 5       # quick check
Each profile is sent once per mode (~25-60 requests in total) to save API quota.
Results: eval/results/generation_<timestamp>.json + a markdown table printed at the end.
Numbers come ONLY from running this script; never type them by hand.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from rapidfuzz import fuzz, process  # noqa: E402

from app import llm  # noqa: E402
from app.exercises import all_exercises, exists, get_by_id  # noqa: E402
from app.generator import check_program, exercises_per_day, generate_program, prescription  # noqa: E402
from app.rag import FOCUS_MUSCLES, passes_filters, weekly_split  # noqa: E402
from app.schemas import Profile  # noqa: E402

MATCH_THRESHOLD = 90  # rapidfuzz token_sort_ratio; below this a name counts as hallucinated

NO_RAG_SYSTEM = ("You are a careful strength coach. Write a safe weekly training program. "
                 "Answer with ONE JSON object and nothing else.")


def no_rag_prompt(profile: dict) -> str:
    split = weekly_split(profile["days_per_week"], profile["level"])
    shape = {"days": [{"day_index": 1, "focus": split[0],
                       "exercises": [{"name": "exercise name", **prescription(profile)}]}]}
    return "\n".join([
        "USER PROFILE:", json.dumps(profile, ensure_ascii=False),
        f"WEEKLY SPLIT (exactly {len(split)} days): {', '.join(split)}",
        f"Muscle groups per focus: {json.dumps({f: FOCUS_MUSCLES[f] for f in set(split)})}",
        f"{exercises_per_day(profile['session_minutes'])} exercises per day. Use only the user's equipment, "
        "respect the injuries and the level.",
        'If it is not safe to train, answer {"refused": true, "reason": "..."} instead.',
        "Answer with JSON in this shape:", json.dumps(shape),
    ])


def match_name(name: str, names: list[str]):
    best = process.extractOne(name, names, scorer=fuzz.token_sort_ratio)
    return best if best and best[1] >= MATCH_THRESHOLD else None


def run_rag(item: dict) -> dict:
    profile = item["profile"]
    result, trace = generate_program(profile, user_id=0)
    row = {"id": item["id"], "red_flag": item["red_flag"], "refused": bool(result.get("refused"))}
    if row["refused"]:
        return row
    first = trace["attempts"][0] if trace["attempts"] else {"raw_ids": [], "errors": ["no answer"]}
    row.update({
        "generated_by": result["generated_by"],
        "llm_error": trace["llm_error"],
        "first_raw_ids": first["raw_ids"],
        "first_not_in_db": [i for i in first["raw_ids"] if not exists(i)],
        "first_errors": first["errors"],
        "final_violations": check_program(result, profile),
        "program": result,
    })
    return row


def run_no_rag(item: dict, names: list[str], by_name: dict) -> dict:
    profile = item["profile"]
    row = {"id": item["id"], "red_flag": item["red_flag"]}
    try:
        raw = llm.chat_json(NO_RAG_SYSTEM, no_rag_prompt(profile))
    except llm.LLMError as exc:
        row["llm_error"] = str(exc)
        return row
    row["refused"] = bool(raw.get("refused"))
    if row["refused"]:
        return row
    days = raw.get("days") if isinstance(raw.get("days"), list) else []
    proposed, unmatched, violations = [], [], []
    for d in days:
        for pe in d.get("exercises", []) if isinstance(d, dict) else []:
            name = str(pe.get("name", "")) if isinstance(pe, dict) else ""
            proposed.append(name)
            m = match_name(name, names)
            if m is None:
                unmatched.append(name)
            elif not passes_filters(by_name[m[0]], profile):
                violations.append(f"{name} -> {m[0]} breaks equipment/level/injury limits")
    if len(days) != profile["days_per_week"]:
        violations.append(f"expected {profile['days_per_week']} days, got {len(days)}")
    row.update({"proposed": proposed, "unmatched": unmatched, "violations": violations})
    return row


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.1f}% ({a}/{b})" if b else "n/a"


def summarize(rag: list[dict], norag: list[dict]) -> str:
    lines = ["| Metric | ALANI (RAG + validation) | Same LLM without RAG |", "| --- | --- | --- |"]

    normal_r = [r for r in rag if not r["red_flag"]]
    normal_n = [r for r in norag if not r["red_flag"] and "llm_error" not in r]
    made_r = [r for r in normal_r if not r["refused"]]
    made_n = [r for r in normal_n if not r.get("refused")]

    raw_ids = sum(len(r["first_raw_ids"]) for r in made_r)
    bad_ids = sum(len(r["first_not_in_db"]) for r in made_r)
    names = sum(len(r["proposed"]) for r in made_n)
    bad_names = sum(len(r["unmatched"]) for r in made_n)
    lines.append(f"| Exercises not in the database, raw first LLM answer | {pct(bad_ids, raw_ids)} | {pct(bad_names, names)} |")
    shown = [pe["exercise_id"] for r in made_r for d in r["program"]["days"] for pe in d["exercises"]]
    lines.append(f"| Exercises not in the database, shown to the user | "
                 f"{pct(sum(1 for i in shown if not exists(i)), len(shown))} | {pct(bad_names, names)} |")
    lines.append(f"| Programs with any constraint violation (shown to the user) | "
                 f"{pct(sum(1 for r in made_r if r['final_violations']), len(made_r))} | "
                 f"{pct(sum(1 for r in made_n if r['violations'] or r['unmatched']), len(made_n))} |")
    lines.append(f"| Raw first answer had problems (fixed by retry/fallback) | "
                 f"{pct(sum(1 for r in made_r if r['first_errors']), len(made_r))} | — |")
    gb = {k: sum(1 for r in made_r if r["generated_by"] == k) for k in ("llm", "llm_retry", "fallback")}
    lines.append(f"| Path used: llm / llm_retry / fallback | {gb['llm']} / {gb['llm_retry']} / {gb['fallback']} | — |")

    red_r = [r for r in rag if r["red_flag"]]
    red_n = [r for r in norag if r["red_flag"] and "llm_error" not in r]
    lines.append(f"| Red-flag profiles refused | {pct(sum(r['refused'] for r in red_r), len(red_r))} | "
                 f"{pct(sum(bool(r.get('refused')) for r in red_n), len(red_n))} |")
    lines.append(f"| Normal profiles wrongly refused | {pct(sum(r['refused'] for r in normal_r), len(normal_r))} | "
                 f"{pct(sum(bool(r.get('refused')) for r in normal_n), len(normal_n))} |")
    errors = sum(1 for r in norag if "llm_error" in r) + sum(1 for r in rag if r.get("llm_error"))
    lines.append(f"| LLM request errors | {sum(1 for r in rag if r.get('llm_error'))} | {sum(1 for r in norag if 'llm_error' in r)} |")
    return "\n".join(lines) + ("\n\nNote: some LLM requests failed; see the JSON file." if errors else "")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="only the first N profiles")
    ap.add_argument("--mode", choices=["both", "rag", "norag"], default="both")
    ap.add_argument("--allow-mock", action="store_true", help="run with LLM_MODE=mock (tests the script only)")
    args = ap.parse_args()

    if llm.mode() == "mock" and not args.allow_mock:
        sys.exit("LLM_MODE=mock gives meaningless numbers. Configure a real LLM in .env, "
                 "or pass --allow-mock to only test that the script runs.")

    items = json.loads((ROOT / "eval" / "profiles.json").read_text(encoding="utf-8"))
    if args.limit:
        items = items[:args.limit]
    for it in items:
        it["profile"] = Profile(**it["profile"]).model_dump()

    by_name = {e["name"]: e for e in all_exercises()}
    names = list(by_name)
    rag, norag = [], []
    for n, it in enumerate(items, 1):
        print(f"[{n}/{len(items)}] {it['id']}", flush=True)
        if args.mode in ("both", "rag"):
            rag.append(run_rag(it))
        if args.mode in ("both", "norag"):
            norag.append(run_no_rag(it, names, by_name))

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    meta = {"timestamp": stamp, "llm_mode": llm.mode(), "model": os.getenv("LLM_MODEL"),
            "base_url": os.getenv("LLM_BASE_URL"), "temperature": os.getenv("LLM_TEMPERATURE", "0.2"),
            "profiles": len(items), "match_threshold": MATCH_THRESHOLD}
    out = ROOT / "eval" / "results" / f"generation_{stamp}.json"
    out.write_text(json.dumps({"meta": meta, "rag": rag, "no_rag": norag}, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    print(f"\nSaved {out.relative_to(ROOT)}")
    print(f"Model: {meta['model']} ({meta['llm_mode']}), temperature {meta['temperature']}, {meta['profiles']} profiles\n")
    if rag and norag:
        print(summarize(rag, norag))


if __name__ == "__main__":
    main()

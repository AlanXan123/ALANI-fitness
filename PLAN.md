# PLAN — ALANI

Written: 2026-12-14, before any application code. Authors: Nurken Umirov, Alan Ixanov, Kamil Alimzhanov.

ALANI = Adaptive Lifting Assistant with Neural Intelligence.


## Problem and user

People who want to train effectively but cannot pay a personal coach, or do not know how to
build a plan for their goal, level and available equipment. They need a weekly program that is
safe for their limitations and that changes as they get stronger or miss sessions.

## What the product does

1. Onboarding questionnaire: goal, level, days per week, session length, equipment, injuries, notes.
2. The AI builds a weekly program **only from exercises in a verified exercise database** (RAG).
3. The user logs workouts: sets, reps, weight, RPE (perceived effort, 1-10).
4. Each week the AI adapts the program from the logs (more weight, same, less, or a swap), with a
   reason for every change.
5. Stretch: an AI coach chat that can swap exercises, explain technique (from the database text)
   and adjust the plan around missed sessions.

## The AI feature

- **RAG over our own corpus**: free-exercise-db (887 exercises, public domain). Hard filters
  (equipment, level, injury contraindications) + TF-IDF ranking choose ~50 candidates; the LLM may
  only use their ids. Every LLM output is validated; invalid output is retried once, then replaced
  by a rule-based fallback.
- **Adaptation**: an LLM proposes changes from the logs; a rule baseline (double progression) and
  guardrails (weight change at most ±10%, swaps only to valid exercises) keep it safe.
- **Safety**: red-flag inputs (chest pain, dizziness, fainting, fractures, recent surgery...) are
  refused with advice to see a doctor. ALANI is not medical advice.

## How we measure it

| What | Test set | Metric | Compared with |
| --- | --- | --- | --- |
| Generation | 25 hand-written profiles (8 with injuries, 2 with red flags) | % hallucinated exercises, % programs with constraint violations, red-flag refusal accuracy, fallback rate | Same LLM without RAG (free naming, matched to the database) |
| Adaptation | 20 log scenarios labelled by hand before running | Accuracy vs the label, unsafe changes clipped | Rule baseline vs LLM |
| Quality | 5 programs + 10 coach questions | Rubric 1-5, two raters | — |

## MVP (must work)

Questionnaire → RAG program → log a workout → adapt next week → eval tables in README.
Runs locally from a clean machine with the README.

## Stretch

AI coach chat with tool use (swap_exercise, explain_technique, adjust_for_missed_session).

## Architecture

- `backend/` Python 3.11+, FastAPI, SQLite, pydantic v2, scikit-learn (TF-IDF), pytest.
- `mobile/` Expo + TypeScript + expo-router.
- LLM: any OpenAI-compatible API through env vars; `LLM_MODE=mock` for tests without network.
- API contract: `docs/contract.md`. Changes only through Nurken, recorded in DECISIONS.md.

## Roles

| Member | Agent | Part |
| --- | --- | --- |
| Nurken Umirov | Claude (Claude Code) | Backend API and database (main.py, db.py, schemas.py, exercises.py, docs/contract.md), workout logging endpoints (/workouts), mobile app, integration, README, backup video |
| Alan Ixanov | ChatGPT (Codex) | LLM modules (llm.py, generator.py, baseline.py, adapter.py), /adapt endpoint, adaptation eval |
| Kamil Alimzhanov | Higgsfield | RAG and safety (rag.py, safety.py, data/contraindications.json), generation eval (eval/), coach chat (stretch, /coach) |

## Timeline

1. Phase 0 — skeleton and contract. Blocks the others.
2. Phase 1 — core in parallel: RAG + generation / logs + adaptation / mobile screens.
3. Phase 2 — integration on a phone, full scenario end to end.
4. Phase 3 — evaluation runs, tables into README.
5. Phase 4 — README check on a clean machine, DECISIONS.md, REFLECTION.md, agent logs, tag v1.0,
   backup video, defense rehearsal.

## Risks

- Free LLM API limits (≈50 requests/day on free OpenRouter models): run eval once, debug in mock mode.
- Little time: MVP first, coach chat only if phases 1-3 are done.
- Phone cannot reach the backend: same Wi-Fi, backend on `0.0.0.0`, clear error screen, backup video.
- Contraindication list is hand-made: reviewed by a team member, documented as a limitation.

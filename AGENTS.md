# AGENTS.md — ALANI

## Project
ALANI (Adaptive Lifting Assistant with Neural Intelligence): a mobile app that
generates a weekly workout program from an onboarding questionnaire, using ONLY
exercises from a verified exercise database (RAG), and adapts it week by week
from logged workouts (sets, reps, weight, RPE). Stretch: an AI coach chat.
University final project (Narxoz, AI course). Team: Nurken (backend API and database,
workout logs, mobile app, integration, README, video), Alan (LLM modules, /adapt, adaptation
eval), Kamil (RAG and safety, generation eval, coach chat stretch).

## Stack
- backend/: Python 3.11+, FastAPI, SQLite, pydantic v2, scikit-learn (TF-IDF), pytest
- mobile/: Expo, TypeScript, expo-router
- LLM: any OpenAI-compatible API via env vars LLM_BASE_URL, LLM_MODEL,
  LLM_API_KEY. LLM_MODE=mock returns deterministic fake responses (used by tests).
- Exercise data: backend/data/exercises.json from free-exercise-db (public domain).

## The API contract is fixed
The endpoints and schemas in backend/app/schemas.py and docs/contract.md are the
contract between backend and mobile. Do not rename fields or change shapes. If a
change is really needed, stop and tell the human; they record it in DECISIONS.md.

## Hard rules
1. Never put secrets in code or commits. Read keys from env vars. Keep
   .env.example up to date with variable NAMES only.
2. Every exercise_id that reaches the user must exist in exercises.json.
   Validate LLM output; never trust it.
3. Do not give medical advice. Red-flag inputs (chest pain, dizziness,
   fainting, acute or unexplained pain) -> refuse and advise seeing a doctor.
4. Weight changes from adaptation are capped at +/-10% per week.
5. Tests must pass with LLM_MODE=mock and no network: `cd backend && pytest`.
6. Stay inside the files of the current task. Ask before editing another
   member's module.
7. Small commits with clear messages. The human commits; you propose.

## How to work with the human
- Before writing code, give a short plan (files, functions, tests) and wait.
- After each step, explain in 3-5 plain sentences what the code does and why,
  so the human can defend it orally. The human's English is B1-B2: keep it simple.
- If you are unsure or a library behaves unexpectedly, say so. Do not invent
  APIs, dataset fields or results.
- When you make a mistake and the human catches it, suggest a one-line entry
  for DECISIONS.md: what was wrong, how it was noticed, what was changed.
- Never fabricate evaluation numbers. Eval results come only from running
  the eval scripts.

## Commands
- Backend: cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload --host 0.0.0.0
- Tests:   cd backend && pytest            (tests force LLM_MODE=mock)
- Eval:    python eval/run_generation_eval.py ; python eval/run_adaptation_eval.py
- Mobile:  cd mobile && npm install && npx expo start

# ALANI — Adaptive Lifting Assistant with Neural Intelligence

> Work in progress. Nurken owns this README and will complete it (mobile setup, screenshots,
> evaluation tables, clean-machine check).

ALANI is a mobile app that builds a personalized weekly workout program from a short
questionnaire, using only exercises from a verified exercise database (RAG), and adapts it every
week from the workouts the user logs. ALANI is not medical advice.

## Backend quick start

Requirements: Python 3.11+.

```bash
git clone <repo-url> alani && cd alani
cp .env.example .env            # fill LLM_BASE_URL, LLM_MODEL, LLM_API_KEY (or set LLM_MODE=mock)
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open http://localhost:8000/docs to try the API.

## Tests

```bash
cd backend
pytest          # runs fully offline: tests force LLM_MODE=mock
```

## Mobile app quick start

Requirements: Node 22.13+ or 24, npm. Start the backend first.

```bash
cd mobile
cp .env.example .env            # set EXPO_PUBLIC_API_URL to your computer's address, e.g. http://192.168.1.20:8000
npm install
npx expo start                  # scan the QR code with Expo Go on the phone, or press w for the browser
```

On a phone, `localhost` means the phone itself, so use your computer's Wi-Fi address.
Checked on the web version against the backend with `LLM_MODE=mock`. Not yet checked on a phone.

## Evaluation

```bash
python eval/run_generation_eval.py      # needs a real LLM in .env; ~50 requests
```

Results are saved to `eval/results/` and the summary table is printed.

### Generation eval (real run, 25 profiles, model `qwen2.5:3b` via Ollama, 2026-12-17)

Full details, before and after the repair step: [eval/results/README.md](eval/results/README.md).

| Metric (after repair) | ALANI (RAG + validation) | Same LLM without RAG |
| --- | --- | --- |
| Exercises not in the database, raw first LLM answer | 4.0% (19/472) | 49.2% (32/65) |
| Exercises not in the database, shown to the user | 0.0% (0/473) | 49.2% (32/65) |
| Programs with any constraint violation (shown to the user) | 0.0% (0/23) | 100.0% (23/23) |
| Path used: llm / llm_retry / fallback | 13 / 4 / 6 | — |
| Red-flag profiles refused | 100.0% (2/2) | 0.0% (0/2) |
| Normal profiles wrongly refused | 0.0% (0/23) | 0.0% (0/23) |

### Adaptation eval

Run on 2026-12-17 with `qwen2.5:3b` via Ollama, 20 hand-labelled scenarios
(`eval/log_scenarios.json`), full output in `eval/results/adaptation_20261217-193641-443322.json`.

| Metric | Rule baseline | Guarded LLM adapter |
| --- | --- | --- |
| Accuracy vs expected action | 30.0% (6/20) | 30.0% (6/20) |
| Actions proposed: increase / keep / decrease / swap | 6 / 7 / 4 / 3 | 10 / 0 / 3 / 1 |
| Unsafe weight proposals clipped | — | 1 |
| Proposals rejected by validation (counted as wrong) | — | 6 |

Six LLM answers were rejected by the validator, not by a network error. The adapter counts them as
incorrect and does not use the baseline for them. Both methods score 30%, so this run does not show
that the LLM helps. The first attempt the same day failed on every call because the local model could
not load (low memory); that run is not reported.

### Rubric review of generated programs

Not scored yet. The sheet is `eval/rubric_programs.md`, and the two raters write their scores
into `eval/rubric_scores.csv`.

## Project status

Done:
- Onboarding questionnaire, RAG-based weekly program with a rule-based fallback.
- Workout logging per week and day (reps, weight, RPE), with limits: reps 0–50, weight 0–200 kg.
- Weekly adaptation with a reason for every change, one new week per logged week.
- Users on the phone, week switching, workout history with collapsible sets.
- Generation and adaptation evaluations (tables above).
- Russian interface by default, with an RU / EN switch in the header.
- Coach chat (simple version): one text answer about the current week, red-flag messages refused, medical disclaimer on every answer. It does not change the program.

Open:
- Rubric scores of generated programs (two raters, `eval/rubric_scores.csv`).
- Full check of the mobile app on a phone and a clean-machine run of this README.
- Coach chat is a simple version: it does not change the program, swap exercises or see logged sets. The model's answers are not checked for quality.

Known limits:
- Program and adaptation quality depends on the local model; a fallback is used when the model's answer is invalid.
- The backend has no login: anyone who can reach it can read its data. Use it only on a trusted network.
- Local tests run with `LLM_MODE=mock`; the evaluation tables use the real model.

## Data and libraries

- Exercise database: [free-exercise-db](https://github.com/yuhonas/free-exercise-db) (public domain,
  Unlicense) — `backend/data/exercises.json`.
- Backend: FastAPI, pydantic, scikit-learn, numpy, httpx, python-dotenv, rapidfuzz, pytest.

## Team

Nurken Umirov — backend API and database, workout logs, mobile app, integration, README ·
Alan Ixanov — LLM modules, /adapt, adaptation eval · Kamil Alimzhanov — RAG and safety,
generation eval, coach chat (stretch).

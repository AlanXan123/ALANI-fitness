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

## Evaluation

```bash
python eval/run_generation_eval.py      # needs a real LLM in .env; ~50 requests
```

Results are saved to `eval/results/` and the summary table is printed. Results: _to be added after
the first real run._

## Data and libraries

- Exercise database: [free-exercise-db](https://github.com/yuhonas/free-exercise-db) (public domain,
  Unlicense) — `backend/data/exercises.json`.
- Backend: FastAPI, pydantic, scikit-learn, numpy, httpx, python-dotenv, rapidfuzz, pytest.

## Team

Nurken Umirov — backend API and database, workout logs, mobile app, integration, README ·
Alan Ixanov — LLM modules, /adapt, adaptation eval · Kamil Alimzhanov — RAG and safety,
generation eval, coach chat (stretch).

# REFLECTION — ALANI

> **DRAFT — written by the coding agent from the repository, not by the team.**
> The three authors must rewrite this in their own words before the defense. Every number
> below comes from the files named in brackets; check them against the files, not against this draft.

## What we built

ALANI builds a weekly workout program from a short questionnaire. It uses only exercises from
a verified database (free-exercise-db, 887 exercises). Users log their workouts, and each week the
program is adapted from those logs. The backend is FastAPI with SQLite. The mobile app is Expo
with TypeScript, and it runs on a phone or in a browser. [README.md, PLAN.md]

## What works

- Onboarding, program generation, workout logging, history and adaptation are all wired end to end.
  The mobile flow was checked in a browser against the backend in mock mode. It was not checked on a phone.
- Offline tests: 343 pass with `LLM_MODE=mock` (2026-12-20). [`cd backend && pytest`]
- Generation eval, 25 profiles, after the repair step: 0 of 473 invented exercises reached the
  user, against 49.2% without the database. 0 of 23 programs had constraint violations, against
  100% without it. Both red-flag profiles were refused. [eval/results/README.md]

## What does not work yet

- Adaptation is not better than the rule baseline. Both score 30% (6/20) on the 20 labelled
  scenarios. Six LLM answers were rejected by validation. [eval/results/adaptation_20261217-193641-443322.json]
- The rubric review of generated programs has no scores yet: eval/rubric_scores.csv is empty. [eval/rubric_scores.csv]
- The coach chat (stretch) is a simple version: one text answer per question, no tools, no plan changes. [backend/app/coach.py]
- The mobile app has not been run on a phone.
- The red-flag check and the contraindication list are keyword rules. They are a safety net, not a
  medical assessment. The Kazakh wording has not been checked by a native speaker. [DECISIONS.md]

## Where the coding agent was wrong

These are recorded in DECISIONS.md with the way each one was noticed. The main ones:
- A shoulder rule let "Upright Cable Row" through, because a keyword did not match a name with a word in between.
- Red-flag keywords matched inside normal words, and a negation hid a later red flag.
- The fallback could save a week that broke the constraints.
- The mobile client was written before the contract file was read, so it was checked against the
  contract afterwards. It matched.

## What we would do differently

[Team to write.]

## Team roles, as recorded in PLAN.md

Nurken Umirov: backend API and database, workout logs, mobile app, integration, README.
Alan Ixanov: LLM modules, adaptation, adaptation eval. Kamil Alimzhanov: RAG and safety, generation
eval, coach chat (stretch).

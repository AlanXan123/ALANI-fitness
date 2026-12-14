# DECISIONS

Important decisions, including where the agent was wrong and how we noticed. Newest at the bottom.
Format: context, decision, why, who. Agent mistakes are marked **[agent error]**.

## 2026-12-14 — Mobile app, not a website (Nurken, team)
Decided in November while choosing the topic. Expo lets the same code run on a phone (Expo Go)
and in a browser, which also gives us a fallback for the live demo.

## 2026-12-14 — Late start, honest dates (team)
The repository was started on 14 December, after the course's code freeze date. We wrote to the
instructor the same night. All commit dates and documents keep their real dates.

## 2026-12-14 — Agentic tool for Nurken's part (Nurken)
Phase 0-1 of Nurken's part (skeleton, RAG, generation, safety, generation eval) was built with
Claude working as an agent in a cloud workspace: it planned, wrote files, ran pytest and fixed
failures, then the code was moved into this repository. Further work continues in Claude Code
inside the repository. Session transcript: agent-logs/.

## 2026-12-14 — free-exercise-db as the RAG corpus (Nurken)
887 exercises with id, level, equipment, category, muscles and instructions; public domain
(Unlicense). We keep only categories "strength" and "powerlifting" for programs (no stretching,
cardio, olympic lifts, strongman), and map user level "advanced" to the dataset level "expert".

## 2026-12-14 — TF-IDF + hard filters instead of embeddings (Nurken)
Retrieval = rules first (equipment, level, injuries), then TF-IDF ranking per muscle group.
Why: no second API or heavy model to install, fast, deterministic, and easy to explain. The safety
part is in the rules, not in the ranking, so a weak ranking cannot produce an unsafe exercise.
Limitation: TF-IDF ranking is crude (e.g. cable chest press can rank above barbell bench press);
the LLM then chooses among candidates. A small bonus for compound lifts was added.

## 2026-12-14 — The LLM may only use candidate ids; names come from the database (Nurken)
Every LLM answer is validated (ids exist and are in the candidate list, day count, 3-8 exercises
per day, no repeats, constraints). One retry with the list of errors, then a rule-based fallback.
`generated_by` ("llm" / "llm_retry" / "fallback") was added to Program so this is visible in the
app and measurable in the eval. The exercise name shown to the user is taken from the database even
if the LLM writes a different name.

## 2026-12-14 — One LLM client for everyone, OpenAI-compatible, with mock mode (Nurken)
`backend/app/llm.py` is the only place that calls the LLM. The provider is chosen by env vars, so
we can switch between free and paid providers without code changes. `LLM_MODE=mock` lets tests run
without network or quota (important with ~50 free requests/day). If a provider rejects
`response_format`, the client retries once without it.

## 2026-12-14 — Contraindications are hand-made and conservative (Nurken)
`backend/data/contraindications.json` maps each injury to excluded primary muscles, name keywords
and categories. It is not medical advice; when unsure we exclude. **To do before the defense:** a
team member who trains reviews the list and signs off here.

## 2026-12-14 — [agent error] Shoulder injury still allowed "Upright Cable Row" (Nurken)
What happened: the agent's first contraindication list used the keyword "upright row". We printed
the candidates for a hypertrophy profile with a shoulder injury and saw "Upright Cable Row" in the
list: the word "Cable" sits between "Upright" and "Row", so the keyword did not match.
Fix: keyword changed to "upright"; also added "bent press" and "guillotine" after reading the list
of remaining pressing exercises. A regression test was added
(`test_shoulder_injury_excludes_upright_rows`).
Lesson: keyword rules must be checked against the real dataset output, not only written.

## 2026-12-14 — [agent error] Red flag "heart" was too broad (Nurken)
The first red-flag list contained just "heart", so "I track my heart rate" would refuse a normal
user. Noticed while reviewing the list. Changed to "heart condition / attack / disease / problem"
and added "I track my heart rate" to the tests of normal notes.

## 2026-12-14 — Red-flag check refuses instead of adapting (Nurken)
If the notes mention chest pain, dizziness, fainting, fracture, recent surgery, pregnancy, etc.
(English and Russian), ALANI does not build a program and recommends a doctor. Simple keyword
matching with basic negation ("no chest pain" passes). Limitation: it can miss other wording; it is
a safety net, not a diagnosis.

## 2026-12-14 — Roles redistributed (Nurken, team)
Context: the team changed the split of work today (PLAN.md, Roles table). What changed:
- Nurken: backend API and database (main.py, db.py, schemas.py, exercises.py, docs/contract.md),
  workout logging endpoints (/workouts), mobile app, integration, README, video.
- Alan: LLM modules (llm.py, generator.py, baseline.py, adapter.py), the /adapt endpoint,
  adaptation eval.
- Kamil: RAG and safety (rag.py, safety.py, backend/data/contraindications.json), generation eval
  (eval/), coach chat (stretch, /coach).
The AI modules that Nurken wrote in the earlier agent session (llm.py, generator.py, rag.py,
safety.py, the contraindication list and the generation eval) are handed over to Alan and Kamil as
listed above. From now on they review and own them; Nurken keeps the API contract. Contract
changes still go through Nurken with an entry here.
Why: each member owns the modules they will explain at the defense.
Open: the rubric evaluation (PLAN.md, Quality row) was Kamil's before and is not in the new split;
the team still has to assign it.

## 2026-12-14 — POST /workouts checks the log against its program (Nurken)
Context: /workouts saved any program_id, day_index and exercise_id, so a log could point at another
user's program or at exercises the user never had that day.
Decision: the endpoint returns 404 for an unknown user or program, and 400 when the program belongs to
another user, when day_index is not a day of that program, or when an exercise_id is not in that day.
The error line in docs/contract.md was updated to list the 400 case. The response shapes did not change.
Why: a workout log must match the program it belongs to, or the adaptation step (/adapt) would learn
from data that does not match any real session.
Tests: backend/tests/test_workouts.py has one test per case, and checks that a rejected log is not saved.

## 2026-12-14 — [agent error] Negation hid a later red flag (Kamil)
What happened: `find_red_flags` looked only at the first place where a flag appears. The note
"I had no chest pain before, but now chest pain when I run" passed, because the first "chest pain"
has "no" before it. Noticed in my review of safety.py with a hand-written list of phrases.
Fix: every occurrence is checked; the flag counts if at least one is not negated. The negation
word must now be a whole word ("piano chest pain" is not a negation).
Tests: backend/tests/test_red_flags.py, including the labels of all 25 profiles in eval/profiles.json.

## 2026-12-14 — [agent error] Red flags matched inside normal words (Kamil)
What happened: flags were plain substrings, so normal notes were refused: "a number of exercises"
(numb), "cooperation" (operation), "операционист" (операци), "от всего сердца" (сердц).
Fix: every flag is a small pattern that must start and end on a word boundary. Two Russian idioms
with "сердца" are removed from the text before matching.
Kept conservative on purpose: "my blood pressure is normal", "давление в норме" and "surgery 10 years
ago" are still refused. Limitation: "I don't have chest pain" is also refused, because only a
negation word directly before the flag is understood.

## 2026-12-14 — Red-flag list extended: English, Russian, Kazakh (Kamil)
Context: I wrote 65 dangerous phrases by hand to test the old list; 62 of them passed without a
refusal (for example "my chest hurts", "I passed out", "боли в груди", "кружится голова").
Decision: added this wording as patterns (chest and heart, fainting, breathing, fractures and
surgery, strong or unexplained pain, numbness, blood pressure, pregnancy). Added five Kazakh phrases:
"кеуде ауырады", "басым айналады", "есімнен танып", "сынық", "жүкті".
Open: the Kazakh wording must be verified by a teammate who speaks Kazakh. Transliterated text
("golovokruzhenie") and other Kazakh wording are not covered. It is still keyword matching: a safety
net, not a diagnosis. The phrases are my own test list, not a sample of real users.

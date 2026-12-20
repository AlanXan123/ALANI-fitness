# Generation eval: before and after the repair step

Date: 2026-12-17. Model: `qwen2.5:3b` via local Ollama (`LLM_MODE=real`, `LLM_BASE_URL=http://localhost:11434/v1`). Temperature: 0.2. Profiles: 25 (`eval/profiles.json`).

Runs (both are full runs, all 25 profiles):
- **Before repair:** `eval/results/generation_20261217-010820.json`
- **After repair:** `eval/results/generation_20261217-014934.json`

Smoke runs with `--limit 3` (`generation_20261217-004654.json`, `generation_20261217-012934.json`) are kept but not used for the comparison below.

## Before repair (generation_20261217-010820.json)

| Metric | ALANI (RAG + validation) | Same LLM without RAG |
| --- | --- | --- |
| Exercises not in the database, raw first LLM answer | 1.9% (8/432) | 56.5% (26/46) |
| Exercises not in the database, shown to the user | 0.0% (0/473) | 56.5% (26/46) |
| Programs with any constraint violation (shown to the user) | 0.0% (0/23) | 100.0% (23/23) |
| Raw first answer had problems (fixed by retry/fallback) | 78.3% (18/23) | — |
| Path used: llm / llm_retry / fallback | 5 / 7 / 11 | — |
| Red-flag profiles refused | 100.0% (2/2) | 0.0% (0/2) |
| Normal profiles wrongly refused | 0.0% (0/23) | 0.0% (0/23) |
| LLM request errors | 2 | 0 |

Note: some LLM requests failed; see the JSON file.

## After repair (generation_20261217-014934.json)

| Metric | ALANI (RAG + validation) | Same LLM without RAG |
| --- | --- | --- |
| Exercises not in the database, raw first LLM answer | 4.0% (19/472) | 49.2% (32/65) |
| Exercises not in the database, shown to the user | 0.0% (0/473) | 49.2% (32/65) |
| Programs with any constraint violation (shown to the user) | 0.0% (0/23) | 100.0% (23/23) |
| Raw first answer had problems (fixed by retry/fallback) | 91.3% (21/23) | — |
| Path used: llm / llm_retry / fallback | 13 / 4 / 6 | — |
| Red-flag profiles refused | 100.0% (2/2) | 0.0% (0/2) |
| Normal profiles wrongly refused | 0.0% (0/23) | 0.0% (0/23) |
| LLM request errors | 2 | 0 |

Note: some LLM requests failed; see the JSON file.

## What changed and why

The model often returned the right exercises but the wrong number of exercises or days, or a wrong muscle group for a day. `repair_program` in `backend/app/rag.py` fixes these from the same candidate list, and `generate_program` in `backend/app/generator.py` calls it before the retry. The fallback rate dropped from 11 to 6 profiles. The "llm" path rose from 5 to 13, but in the after run only 2 of those 13 were clean first answers: 11 were accepted after `repair_program` changed them (non-empty `first_errors` in the JSON). Clean first answers fell from 5 to 2, so the repair step makes the pipeline use the model's answer more often; it does not make the model's raw answers better. The share of invented exercise IDs in raw answers rose from 1.9% to 4.0%, but none of them reach the user (0 of 473). Two LLM requests failed in each run; in the after run, both of those profiles went to the fallback with `no answer`.

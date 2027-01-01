# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Electricity Bill Splitter: a FastAPI app (plain HTML/JS frontend, no build step) that splits one main electricity bill among users with sub-meters, and stores monthly results in Neon PostgreSQL. Deployed on Render (`render.yaml`).

## Commands

`./build.sh` is the single entry point (it auto-loads `.env`; `build.ps1` is the Windows equivalent):

- `./build.sh install` — pip install `requirements.txt`
- `./build.sh run` — uvicorn with `--reload` on http://localhost:8000
- `./build.sh test` — `pytest -v`
- Single test: `python3 -m pytest tests/test_calc.py::<test_name> -v`

DB setup is automatic and runs once: on startup the FastAPI `lifespan` calls `db.ensure_schema()`, which checks the one-row `schema_info` table and, only if `SCHEMA_VERSION` (in `app/db.py`) is newer than what is recorded, runs `db/schema.sql` (only `CREATE ... IF NOT EXISTS`) over `DATABASE_URL_UNPOOLED` under a Postgres advisory lock, then records the version. It must never drop or alter existing tables or data — the database is live. There is no migration tool; a future column change needs its own additive `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` in `schema.sql` plus a `SCHEMA_VERSION` bump.

## Architecture

- `app/calc.py` — the **only** place the split maths lives. Pydantic models (`BillInput`, `BillResult`, ...) plus `calculate()`. Uses `Decimal` with ROUND_HALF_UP; rate rounded to `rate_decimals` (default 1), per-user amounts rounded to whole rupees. Steps are documented in the module docstring and README; the worked example (Oct 2026) is the reference case in `tests/test_calc.py` (`OCT_2026`).
- `app/db.py` — psycopg 3 access with `dict_row`; a new connection per call. `DATABASE_URL` / `DATABASE_URL_UNPOOLED` come from the environment, falling back to the committed project `.env` (committed deliberately, by the owner's choice; Render reads it from the repo). Saving is delete-then-insert in one transaction keyed on `bill_month` (stored as the 1st of the month, UNIQUE), so re-saving a month replaces it. `bill_user` rows cascade on delete and are ordered by `position`.
- `app/main.py` — FastAPI routes. `/api/calculate` is stateless; `/api/bills` POST calculates and saves. `/api/bills/latest` must stay declared before `/api/bills/{bill_id}`. `RuntimeError` (missing `DATABASE_URL`) and `psycopg.OperationalError` are mapped to 503 with a readable message. `/health` is the Render health check.
- `app/static/` — `index.html`, `app.js`, `share.js`, `style.css`, served at `/static`; `/` returns `index.html`.

## Tests

- `tests/test_calc.py` needs no DB.
- `tests/test_api.py` save/list/delete tests are skipped unless `RUN_DB_TESTS=1` — they hit the live Neon database (its URL is in `.env`). They use year 1999 and the `clean_db` fixture deletes those rows before and after; use 1999 months for any new DB tests. `TestClient` is not used as a context manager, so the startup schema step does not run in tests.

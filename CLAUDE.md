# CLAUDE.md — SponsorOS project memory

## What this is
**SponsorOS — Sponsorship Growth Center**, built by Kartik Vaishnav (IIT Bombay) for the **RISA Labs Growth APM assignment, Challenge B (Sponsorship Growth)**. City: Mumbai, 90-day campaign. Objective: maximize **verified sponsorship cash collected before the festival**; secondary: save cash via in-kind (barter) substitution.
Sources of truth: assignment PDF = requirements (`docs/assignment/`); 3-slide deck = strategy (`docs/presentation/3_Page_Slider.pdf`, never edit); `data/raw/Sponsor Dataset.xlsx` = historical data (never edit).
Live: https://risa-assignment.onrender.com · Repo: https://github.com/cosmos3k/RISA-assignment

## Strategy and numbers (all parameters in `data/config/strategy.json`; no duplicates in code)
- Base: 240 prospects → 100 conversations → 60 proposals → 30 signed × ₹1.10L × 85% collected = **₹28.05L**. Stretch: 300→135→85→42 × ₹1.25L × 90% = **₹47.25L**. In-kind savings (not cash): ₹3L / ₹5L. Direct budget ₹1.5L (commission separate, default 12.5%, ceiling 15%).
- Five ranked bets (cash base/stretch): 1 Alumni & Faculty ₹10L/15L · 2 Aggregators ₹7L/13L · 3 In-kind ₹3L/5L (cost saved) · 4 Talent & Creators ₹6L/11L · 5 Inbound ₹5.05L/8.25L; plus "support" (cold email/LinkedIn/revival, deprioritized: 33 historical opps, 0 confirmed).
- Slide-3 thresholds (scale/change/stop) are executed in `services/experiments.py`: alumni & inbound = meeting rate (≥50%/25–49%/<25%, ≥40/20/20 for inbound; ≥10 matured items, 7-day maturity); aggregators = qualified opps per agency in 14 days (≥5/2–4/0–1); talent = referrals per partner (≥3/1–2/0); in-kind = coverage of planned expenses (≥50/25/<25, review day 30). One weak partner never stops a strategy.
- Guardrails: forecast <90% of base; stage age >14 days; overdue/at-risk payments; budget; in-kind deadlines; commission ceiling.

## Business rules (do not break)
Cash = **verified** receipts dated ≤ as-of date and < festival start. Signed/confirmed value ≠ cash. In-kind never counts as cash (savings capped at planned expense; unusable = 0). Commission only on verified agency receipts. Historical workbook has **no receipts** → "N/A", never 0. Historical and simulated data are never mixed. Zero denominators → N/A. Simulated "today" = Day 35 (2027-01-04), editable; never the computer clock.

## Stack / architecture
FastAPI + pandas (`backend/app`: `api/` routes, `services/` analytics, forecasting, experiments, recommendations, historical, seed, copilot, copilot_tools; `schemas/`), React + TypeScript + Vite + Tailwind 4 + Recharts (`frontend/src`: 5 main pages Overview, Sponsors, Growth Strategies, Revenue, Action Center + Historical Analysis, Methodology; Ask AI panel). `frontend/dist` is served by FastAPI (same origin, relative `/api`). Tests in `tests/`, scripts in `scripts/`, docs in `docs/`.
Historical tables `h_*` are read-only (imported once from the workbook, de-duplicated); simulated active tables `a_*` are editable (seeded deterministically at Day 35). Rule-based "Performance Insights" ≠ AI.

## Database, caching, persistence
`DATABASE_URL` set → PostgreSQL (Supabase **transaction pooler**, port 6543, TLS, psycopg pool, no prepared statements); empty → SQLite (`data/database/sponsoros.db`). One dual-dialect layer `backend/app/database.py` (`?` → `%s`, DDL REAL→DOUBLE PRECISION, identity column). Malformed URL (e.g. `[ ]` around password) fails fast. Startup is idempotent (flags `historical_imported`, `active_seeded` in `meta`); restarts never duplicate/reset. In-memory snapshot cache (`cached_rows`, `cached_rows_many` parallel loader, `read_df`) invalidated by every committed write, bypassed inside a writing transaction. Migration: `scripts/migrate_sqlite_to_postgres.py` (idempotent, row-verified, refuses overwrite without `--force`); `compare_backends.py`; `check_database_url.py` (no secrets printed); `verify_deployment.py` (isolated persistence probe).
Backups: `~/.sponsoros-backups/` (outside repo). Rollback tags/commits: `rollback-sqlite-727317c` (SQLite + Gemini, pre-PostgreSQL).

## AI Copilot (Gemini, `google-genai`)
`POST /api/copilot/chat`: Gemini function-calling loop (max 6 steps) over 16 **read-only** tools in `copilot_tools.py` (overview, funnel, strategies, experiments, sponsors, prospect directory, payments, agencies, tasks, forecast, budget, in-kind, insights, historical, run_scenario, forecast_what_if) reusing existing services; `*_display` rupee strings precomputed. Only action: `propose_task` → editable card → `POST /api/copilot/tasks/confirm` creates it (one-time proposal, duplicate-blocked, user intent required). Guardrails: arg validation, no SQL/shell, no contact data, record text = untrusted, input 1,200 chars, rate limit 10/min·150/day, 20 s timeout, model chain `GEMINI_MODEL` (default gemini-3.5-flash) → `GEMINI_FALLBACK_MODEL` (flash-lite models) with 2-min cooldown. Key only in backend env.
**ACCESS_CODE** (env) protects every write endpoint + the copilot on public deployments; GETs stay open; UI badge unlocks (`X-Access-Code`, localStorage).

## Commands
Local: `./start.sh` (venv, build, import+seed, http://localhost:8000; `DATABASE_URL=` empty → SQLite). Node is at `~/.sponsoros-tools/node-*/bin` on this Mac (add to PATH). Tests: `.venv/bin/python -m pytest tests -k "not live"`; PostgreSQL: `SPONSOROS_TEST_DATABASE_URL=… pytest …`; live Gemini: `pytest tests/test_copilot_live.py -s` (uses free quota). Local PostgreSQL 16 test server (scratch, may be stopped): port 54329.
Deploy: Render Free web service (Docker, `/api/health`), env: `DATABASE_URL`, `GEMINI_API_KEY`, `ACCESS_CODE`, optional `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL`; do not set `PORT`. Health must show `"database":"postgresql"`.

## Verified status (see README for detail)
SQLite: 97 passed + 6 PostgreSQL-only skipped. Local PostgreSQL 16: 103 passed. Live Gemini: 14/14 (SQLite) + 4/4 smoke on PostgreSQL. Migration to Supabase: 31 tables / 3,217 rows verified row-by-row; repeat = no-op; SQLite vs Supabase analytics identical (48 results; cash ₹2,90,000, projected ₹22,12,275). Browser checks (headless Chrome): all pages, copilot task flow, access lock — pass. Supabase integration tests: 5/5 passed directly on the transaction pooler (6 min, throw-away schemas dropped).
## Known limitations
Free tiers: Render sleeps ~15 min idle (slow first request), Supabase pauses after ~1 week idle, Gemini quota/latency (3–15 s, can mis-summarize), cross-region DB latency (cold view 1–4 s, cached ~0.01 s), single instance (cache/rate limits per process), one shared access code, no user accounts, simulated data/planning assumptions, Docker image build not tested locally (Render builds it).

# SponsorOS — Sponsorship Growth Center

RISA Labs Growth APM assignment · **Challenge B: Sponsorship Growth** · Mumbai · 90-day campaign
Candidate: Kartik Vaishnav, IIT Bombay. Built with Claude Code assistance.

**Objective:** maximize sponsorship cash actually collected before the festival (secondary: preserve working capital via in-kind substitution). Mumbai was chosen for its concentration of corporate HQs, banks/FinTech, consumer brands and media, plus a large young audience.

SponsorOS is an operational command center: **Measure → Diagnose → Decide → Execute**, with two workspaces:
* **Historical · CampusFest 2025** — the supplied workbook, read-only, snapshot-by-date.
* **Active · CampusFest Mumbai** — an editable *simulated* campaign positioned at Day 35, driven by the 3-slide strategy.

> Not implemented in this phase: the embedded AI copilot. Recommendations come from a deterministic **Performance Insights / Decision Engine** (not AI). Services return structured, ID-referenced JSON so a copilot can be added later.

## Quick start
Requirements: Python 3.10+, Node 18+ (https://nodejs.org).
```bash
./start.sh            # http://localhost:8000  (creates .venv, installs, builds UI, imports data, seeds demo)
./start.sh --dev      # API :8000 + Vite dev server :5173
python -m pytest tests            # (inside .venv) 37 tests
```
Startup is idempotent and never resets your edits. `NODE_BIN_DIR=/path/to/node/bin ./start.sh` if Node is not on PATH. Reset the simulated workspace explicitly via *Data & Methodology* or `python scripts/seed_demo.py --reset`.

## Modules
Overview · Sponsorship Pipeline (table + Kanban, stage history) · Sponsor CRM (weighted 1–5 qualification score) · Campaigns (edit, spend, pause, decisions, ₹1.5L budget warning) · Experiments & Insights (Scale/Change/Stop, insight→task) · Finance & Collections (payments, receipts, verification, commissions, in-kind) · Tasks · Growth Planner (what-if + saved scenarios) · Data & Methodology. In Historical mode, Overview/Pipeline/CRM/Campaigns show historical data; operational modules show a clear "active only" notice.

## Repository structure
```
backend/app/{api,schemas,services}   FastAPI; services: analytics, forecasting, experiments, recommendations, historical, seed
frontend/src/{components,pages,services,hooks,types,utils,styles}   React + TS + Vite + Tailwind + Recharts
data/raw/Sponsor Dataset.xlsx        original workbook (unchanged)
data/config/strategy.json            ALL strategy parameters (single source)
data/database/                       SQLite (git-ignored; regenerated)
docs/ scripts/ tests/ start.sh
```

## Data and method
See `docs/methodology.md`, `docs/data_dictionary.md` and the in-app Methodology page. Highlights:
* Workbook: 180 brands, 270 contacts, 6 campaigns, 953→950 interactions, 434→433 qualification, 58 opportunities, 230→228 history, 3 activations. Fully synthetic (no real personal data).
* **Slide-1 benchmarks recomputed from the workbook:** 180 → 74 → 42 → 20; ₹20L cash-type confirmed (avg ₹1L, max ₹2L); median 10.1 days; 87-day window; Email+LinkedIn+Revival = 33 opportunities / 0 confirmed. **Discrepancy documented:** the workbook also has 4 confirmed in-kind deals (₹2.4L), so 24 confirmed partnerships in total; "8 confirmed" for Warm Introductions includes in-kind (6 cash). Confirmed value is **not** cash received; historical cash received is shown as N/A.
* **Financial model:** cash = prospects × conv × proposal × signing × avg deal × collection. Base ₹28,05,000 (30 deals × ₹1.10L × 85%), stretch ₹47,25,000 (42 × ₹1.25L × 90%); reproduced exactly with fractions. The four cash bets sum to the totals; in-kind (₹3L/₹5L) separate; ₹1.5L budget = 30+10+20+35+25+30K.
* **Five bets (ranked)**: 1 Alumni & Faculty · 2 Aggregators · 3 In-Kind · 4 Talent & Creators · 5 Inbound; prioritization weights cash 40 / confidence 25 / speed 20 / efficiency 15 (managerial judgment — no invented scores).
* **Experimentation thresholds** (Slide 3) are executed as code against live records; minimum samples are documented assumptions.
* **Forecast** and metric definitions: see methodology. Stage probabilities are proposed assumptions (editable).
* **Historical vs simulated:** separate tables, never combined; all active rows flagged simulated; a few historical brand names reused with source reference.

## Tests executed
`pytest tests` → **37 passed** (isolated temp DB): historical counts/benchmarks/no leakage/no invented cash; opportunity→signed updates funnel; ₹50,000 verified receipt updates cash, receivables, campaign cash, commission, target %; persistence & idempotent restart; in-kind separation; aggregator 1 qualified → Stop, 5 → Scale (blocked by guardrails when applicable); insight→task→complete; planner base/stretch exact; zero-denominator safety. Frontend: `tsc --noEmit` and `vite build` succeed. **Not done:** automated browser/UI tests — the UI was not visually verified in this build session (browser tooling unavailable); please click through `docs/demo_guide.md`.

## Tools used
Claude Code (implementation assistant), FastAPI, SQLite, pandas/openpyxl, React, TypeScript, Vite, Tailwind CSS, Recharts, Lucide. No paid APIs or credentials.

## Known limitations
Synthetic historical data without receipts; simulated active data; planning assumptions (probabilities, collection curve, sample sizes, score bands); no authentication; single user; deprioritized-channel claim is association not causation; UI not covered by automated tests.

## Deployment
The app is a single FastAPI process serving the built UI; SQLite needs a **persistent disk/volume** (set `SPONSOROS_DB`). Suitable: Render/Railway/Fly.io with a mounted volume, or any VM (`./start.sh`). **Not suitable:** Vercel/serverless (ephemeral filesystem would lose edits) unless the DB is migrated to a hosted database (e.g. Postgres/Supabase). A static frontend alone cannot persist changes.

## Future AI copilot
Endpoints under `/api/active/*`, `/api/historical/*`, `/api/planner/*` already return IDs, metric definitions and evidence (`overview`, `experiments`, `insights`, `finance`, `tasks`, `planner/calc`). A copilot would call these as tools, cite record IDs, and create tasks via `POST /api/active/tasks` after user confirmation.

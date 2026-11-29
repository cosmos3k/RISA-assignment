# SponsorOS — Sponsorship Growth Center

RISA Labs Growth APM assignment · **Challenge B: Sponsorship Growth** · Mumbai · 90-day campaign
Candidate: Kartik Vaishnav, IIT Bombay. Built with Claude Code assistance.

**Objective:** maximize sponsorship cash actually collected before the festival (secondary: preserve working capital via in-kind substitution). Mumbai was chosen for its concentration of corporate HQs, banks/FinTech, consumer brands and media, plus a large young audience.

SponsorOS is a focused Growth Command Center built around five questions:

| Section | Question it answers | What is inside |
|---|---|---|
| **Overview** | Are we on track? | 4 KPI cards (verified cash, target, projected cash, shortfall), funnel, strategy summary, top 3 issues; more metrics and the cash trajectory behind "More metrics" |
| **Sponsors** | Which sponsors should we prioritize? | *Sponsor Pipeline* (stage, value, strategy, owner, next action; inline stage edits) and *Sponsor Directory* (weighted 1–5 qualification score); detail drawer with contacts, deals, payments, history, follow-ups |
| **Growth Strategies** | Which strategies are working? | The five ranked bets with target, achieved, budget, live metric, Scale / Change / Stop / Collect more data, next action; expand for experiment design, thresholds, risks, agency/talent-partner results, deals, edit/spend/pause/decision log, create task |
| **Revenue** | Collected vs pending? | *Collections* (verified cash, signed value, still to collect, net after commission; payments with partial/full receipts and verification; agency commissions; in-kind tracker) and *Revenue Planner* (Slide-1 calculator, base/stretch presets, saved scenarios) |
| **Action Center** | What should the team do next? | Rule-based recommendations (high priority first) → task after confirmation; tasks by needs-attention / overdue / upcoming / completed with inline owner, priority, status |
| Historical Analysis *(lower sidebar)* | What did CampusFest 2025 teach us? | Workbook funnel, confirmed cash value, average deal, campaign comparison, key findings → strategy, snapshot date, brand and deal browsers (read-only) |
| Data & Methodology *(lower sidebar)* | How are numbers built? | Import audit, slide-vs-workbook benchmark check, definitions, thresholds, limitations, demo reset |

The simulated CampusFest Mumbai campaign is the default workspace; historical data lives only on the Historical Analysis page and is never mixed with it. Old URLs (`/pipeline`, `/finance`, `/tasks`, …) redirect to the new sections.

> **Not implemented yet: the embedded AI copilot** required by the assignment. Recommendations come from a deterministic **Performance Insights** rules engine and are never labelled AI. The services return structured, ID-referenced JSON so a copilot can be added later.

## Quick start
Requirements: Python 3.10+, Node 18+ (https://nodejs.org).
```bash
./start.sh            # http://localhost:8000  (creates .venv, installs, builds UI, imports data, seeds demo)
./start.sh --dev      # API :8000 + Vite dev server :5173
python -m pytest tests            # (inside .venv) 46 tests
```
Startup is idempotent and never resets your edits. `NODE_BIN_DIR=/path/to/node/bin ./start.sh` if Node is not on PATH. Reset the simulated workspace explicitly via *Data & Methodology* or `python scripts/seed_demo.py --reset`.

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
* `pytest tests` → **46 passed** (isolated temp DB): historical counts/benchmarks/no leakage/no invented cash; deal → signed updates funnel; ₹50,000 verified receipt updates cash, receivables, strategy cash, commission, target %; persistence and idempotent restart; in-kind separation; aggregator 1 qualified → Stop, 5 → Scale (blocked by guardrails when applicable); insight → task → complete; planner base/stretch exact; zero-denominator safety; **regressions**: same-origin relative API URLs, `/api` 404s, uncached `index.html`, Docker `PORT` + `/app/storage`, frontend/API field names, Indian number formatting.
* Frontend: `tsc --noEmit` and `vite build` succeed.
* Browser: headless Google Chrome (Playwright) loaded all 7 pages with no JavaScript errors or failed requests, and ran 19 click-through checks (strategy drill-down, deal editor, recommendation → confirmed task → completed, ₹50,000 receipt → Overview ₹2.90L → ₹3.40L, planner ₹28.05L / ₹47.25L, sponsor drawer, stage edit → funnel, history) on a copy of the database; data persisted across a server restart.

## Incident: "Cannot reach the SponsorOS API"
Root cause: the local server process had been stopped (it was killed while simulating the Railway container) and not restarted, so the already-loaded page could not reach `/api`. The frontend always uses same-origin relative `/api/...` URLs (no hardcoded host), so no code change was needed for routing. Fixes: a server-down banner with Retry, clearer error text, `index.html` served with `no-cache` so a stale build is never shown, and regression tests.

## Tools used
Claude Code (implementation assistant), FastAPI, SQLite, pandas/openpyxl, React, TypeScript, Vite, Tailwind CSS, Recharts, Lucide. No paid APIs or credentials.

## Known limitations
Synthetic historical data without receipts; simulated active data; planning assumptions (probabilities, collection curve, sample sizes, score bands); no authentication; single user; deprioritized-channel claim is association not causation; browser checks were scripted locally, not part of the pytest suite; **AI copilot pending**.

## Deployment
The app is a single FastAPI process serving the built UI; SQLite needs a **persistent disk/volume** (set `SPONSOROS_DB`). Suitable: Render/Railway/Fly.io with a mounted volume, or any VM (`./start.sh`). **Not suitable:** Vercel/serverless (ephemeral filesystem would lose edits) unless the DB is migrated to a hosted database (e.g. Postgres/Supabase). A static frontend alone cannot persist changes.

## Future AI copilot
Endpoints under `/api/active/*`, `/api/historical/*`, `/api/planner/*` already return IDs, metric definitions and evidence (`overview`, `experiments`, `insights`, `finance`, `tasks`, `planner/calc`). A copilot would call these as tools, cite record IDs, and create tasks via `POST /api/active/tasks` after user confirmation.

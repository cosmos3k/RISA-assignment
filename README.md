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

**Ask AI (top-right of every page)** opens the **Growth Copilot**, a Gemini-powered assistant that answers questions, compares strategies, diagnoses problems, runs what-if calculations and proposes tasks — using live SponsorOS data through read-only tools (see *AI Growth Copilot* below). The "Performance Insights" recommendations are a separate deterministic rules engine and are never labelled AI.

## Quick start
Requirements: Python 3.10+, Node 18+ (https://nodejs.org).
```bash
./start.sh            # http://localhost:8000  (creates .venv, installs, builds UI, imports data, seeds demo)
./start.sh --dev      # API :8000 + Vite dev server :5173
python -m pytest tests -k 'not live'   # 72 tests, no network needed
python -m pytest tests/test_copilot_live.py -s   # 14 live Gemini tests (needs GEMINI_API_KEY in .env)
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

## AI Growth Copilot

**In plain words:** you type a question; the SponsorOS server forwards it to Google Gemini together with a menu of 16 "look-up" buttons (tools). Gemini picks the buttons it needs, the server runs them against the live database using the *same* calculations as the dashboards, and Gemini writes the answer from those results. Gemini never touches the database directly and cannot change anything.

```
Browser (Ask AI panel) ──▶ FastAPI /api/copilot/chat ──▶ Gemini (gemini-3.5-flash, auto-fallback to flash-lite models)
                                   ▲                          │ asks for tools (function calling, max 6 steps)
                                   └── read-only tools ◀──────┘   e.g. get_overview, get_strategies, run_scenario
                                        └─ reuse analytics / forecasting / experiments / recommendations / planner services
Task proposals ──▶ confirmation card in the browser ──▶ POST /api/copilot/tasks/confirm ──▶ existing task API (SQLite)
```

**Tools (all read-only, arguments validated):** `get_overview`, `get_funnel`, `get_strategies`, `get_experiments`, `get_sponsors`, `get_prospect_directory`, `get_payments`, `get_agencies`, `get_tasks`, `get_forecast`, `get_budget`, `get_inkind`, `get_insights`, `get_historical`, `run_scenario` (Revenue Planner model), `forecast_what_if` (live-forecast what-if). Plus `propose_task`, which only creates a *proposal*.

**Data grounding.** Every number must come from a tool called in the current turn (history may be stale); tool results carry the source module, simulated campaign day and a data-type label (historical / simulated active / forecast / hypothetical). Rupee amounts arrive pre-formatted (`₹1,42,500`) so the model does not reformat them. The system prompt keeps gross cash, net cash after commission and in-kind savings separate, states the base ₹28.05L / stretch ₹47.25L targets, and forbids describing historical confirmed value as cash received (the dataset has no receipts). Answers show evidence chips listing the data sources used.

**Conversation handling.** The browser keeps the conversation (session storage) and sends the last 12 messages with each question; the server re-validates and truncates them (1,200 characters per question). Because tools are re-run each turn, follow-ups see updated data (e.g. after a payment is recorded).

**Task confirmation workflow.** (1) The model may call `propose_task` only if your message asks for a task or agrees to one (also enforced in code). (2) The server stores a one-time proposal and returns an editable card (title, description, owner, priority, deadline, strategy/sponsor, reason). (3) Nothing is saved until you press **Confirm & create task**; **Cancel** discards it. (4) Duplicates of open tasks or pending proposals are rejected. The confirm endpoint accepts only a proposal id the server issued.

**Security and reliability.** API key only in backend environment (`.env` locally, Railway Variables in production; never in the frontend bundle, GitHub or the ZIP). No SQL/shell access for the model; tool arguments are type/range/enum checked and unknown arguments rejected; contact names/emails are never sent; record text is treated as untrusted data (prompt-injection tested); per-client rate limit (10/min, 150/day); 1,200-character input cap; 20 s API timeout with a 75 s overall budget; bounded tool loop; automatic fallback models with a 2-minute cooldown for a busy model; friendly messages for missing key, invalid key, quota exhaustion and outages. Optional `COPILOT_ACCESS_CODE` protects chat and task-confirm endpoints for hosted demos. If Gemini is unavailable the rest of SponsorOS works unchanged.

**Configuration (environment variables).**

| Variable | Required | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | for AI | Google AI Studio key (free tier is sufficient; do not enable billing) |
| `GEMINI_MODEL` | no (default `gemini-3.5-flash`) | primary model; must support function calling |
| `GEMINI_FALLBACK_MODEL` | no (default `gemini-3.5-flash-lite,gemini-3.1-flash-lite`) | comma-separated fallbacks |
| `COPILOT_ACCESS_CODE` | no | if set, the AI panel asks for this code (share only with evaluators) |
| `SPONSOROS_DB` | Railway: `/app/storage/sponsoros.db` | SQLite location (persistent volume) |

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
* `pytest tests -k 'not live'` → **72 passed** (isolated temp DB): historical counts/benchmarks/no leakage/no invented cash; deal → signed updates funnel; ₹50,000 verified receipt updates cash, receivables, strategy cash, commission, target %; persistence and idempotent restart; in-kind separation; aggregator 1 qualified → Stop, 5 → Scale; insight → task → complete; planner base/stretch exact; zero-denominator safety; deployment regressions; **copilot (fake Gemini)**: tools read-only and validated, no contact data, task proposal/confirm/cancel/duplicate rules, tool-loop bound, missing key, quota and overload fallback, rate limit, access code, no key in frontend or tracked files.
* `pytest tests/test_copilot_live.py` → **14 passed** against the real Gemini API (18 questions): current cash (₹2.90L), forecast gap (₹5.93L), five-strategy comparison, agency diagnosis (Sponsorly India: 1 qualified → Stop), prioritization from records, what-if (+20% deal size → ₹33.66L; deals needed for stretch at 70% collection), historical question without invented receipts, multi-turn follow-ups, unfamiliar question (longest-stalled deal), updated cash (₹3.40L) after a new payment, task proposed-not-created → confirmed → persisted, cancelled → nothing created, duplicate prevention, prompt-injection in a record field ignored, prospect prioritization.
* Frontend: `tsc --noEmit` and `vite build` succeed.
* Browser: headless Google Chrome (Playwright) loaded all 7 pages with no JavaScript errors or failed requests, and ran 19 click-through checks (strategy drill-down, deal editor, recommendation → confirmed task → completed, ₹50,000 receipt → Overview ₹2.90L → ₹3.40L, planner ₹28.05L / ₹47.25L, sponsor drawer, stage edit → funnel, history) on a copy of the database; data persisted across a server restart.

## Incident: "Cannot reach the SponsorOS API"
Root cause: the local server process had been stopped (it was killed while simulating the Railway container) and not restarted, so the already-loaded page could not reach `/api`. The frontend always uses same-origin relative `/api/...` URLs (no hardcoded host), so no code change was needed for routing. Fixes: a server-down banner with Retry, clearer error text, `index.html` served with `no-cache` so a stale build is never shown, and regression tests.

## Tools used
Claude Code (implementation assistant), Google Gemini API via the official `google-genai` SDK (free tier; model `gemini-3.5-flash` with flash-lite fallbacks), FastAPI, SQLite, pandas/openpyxl, python-dotenv, React, TypeScript, Vite, Tailwind CSS, Recharts, Lucide. No paid services are enabled; the only credential is a free Gemini API key, kept in `.env` locally and in Railway Variables in production.

## Known limitations
Synthetic historical data without receipts; simulated active data; planning assumptions (probabilities, collection curve, sample sizes, score bands); no authentication; single user; deprioritized-channel claim is association not causation; browser checks were scripted locally, not part of the pytest suite. **AI copilot:** answers come from a free-tier Gemini key — latency varies (about 3–15 s typical, occasionally longer when Google is busy), the model can occasionally mis-summarize or misread a question (check the evidence chips), it only knows what its 16 tools expose, quota is limited, and the AI cannot change any record. Live tests use the real API and may fail transiently when Google is overloaded.

## Deployment
**Railway variables:** `GEMINI_API_KEY` (required for AI), `GEMINI_MODEL=gemini-3.5-flash` (optional), `GEMINI_FALLBACK_MODEL` (optional), `COPILOT_ACCESS_CODE` (optional, recommended for a public link), `SPONSOROS_DB=/app/storage/sponsoros.db` (optional; Dockerfile default). Mount a Volume at `/app/storage`. The copilot is served from the same public URL (`/api/copilot/*`).

The app is a single FastAPI process serving the built UI; SQLite needs a **persistent disk/volume** (set `SPONSOROS_DB`). Suitable: Render/Railway/Fly.io with a mounted volume, or any VM (`./start.sh`). **Not suitable:** Vercel/serverless (ephemeral filesystem would lose edits) unless the DB is migrated to a hosted database (e.g. Postgres/Supabase). A static frontend alone cannot persist changes.

## Possible next steps for the copilot
Streaming replies, more tools (e.g. per-sponsor history), saving conversations server-side, and an evaluation set of questions with expected answers.

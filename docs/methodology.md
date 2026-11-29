# Methodology

Full, always-current version is in the app: **Data & Methodology** (lower sidebar). Navigation: Overview · Sponsors · Growth Strategies · Revenue · Action Center, plus Historical Analysis and Data & Methodology. Summary:

* **Sources of truth** — workbook = historical observations; `docs/assignment` PDF = requirements; `docs/presentation/3_Page_Slider.pdf` = proposed strategy, transcribed to `data/config/strategy.json`.
* **Snapshots** — cutoff = end of day IST; latest full-state version ≤ cutoff; exact duplicate IDs removed; no future leakage.
* **Cash** — only *verified* receipts dated ≤ as-of and before festival opening. Confirmed/signed value and scheduled payments are never cash. In-kind is cost substitution capped at the planned expense it replaces.
* **Forecast** — actual + signed outstanding × collection rate + open value × stage probability × collection rate; excludes in-kind, after-festival items and already-received cash.
* **Experiments** — exact comparisons against Slide-3 thresholds, applied only after the review day/window and minimum sample (operational assumptions: ≥10 matured qualified introductions/enquiries with 7-day maturity; ≥10 barter proposals; partners judged individually; a strategy is stopped only if every evaluated partner, minimum two, stops).
* **Qualified opportunity** — reached Discovery+ (auto-dated) or explicitly marked.
* **Commission** — rate × attributable verified receipts of agency-sourced opportunities; separate from the ₹1.5L budget.

## Updating strategy.json
Rules/thresholds/cases are read live. Campaign owner/targets/budget are copied to the DB at first init and then edited in-app; config edits never overwrite them. `POST /api/active/campaigns/sync-from-config` adds missing campaigns only; resetting the demo re-initializes from config.

## Decisions shown in the UI
Scale / Change / Stop come straight from the thresholds. *Collect more data* covers both "before the review date" and "review date reached but sample too small" (the API still distinguishes `collecting_data` and `insufficient_evidence`).

## AI copilot
Not implemented in this phase. Recommendations are rule-based and labelled as such.

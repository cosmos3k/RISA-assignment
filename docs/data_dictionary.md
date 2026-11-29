# Data dictionary

## Historical (read-only, imported from `data/raw/Sponsor Dataset.xlsx`) — tables `h_*`
| Table | Source sheet | Key | Notes |
|---|---|---|---|
| h_event, h_targets | Event, Targets | — | Targets are dated full-state versions |
| h_brands / h_contacts | Brands / Sponsor contacts | brand_id / contact_id | |
| h_campaigns | Sponsor campaigns | sponsor_campaign_id (SC01–SC06) | |
| h_interactions | Sponsor interactions | interaction_id | 953 raw → 950 unique |
| h_qualification | Brand qualification | history_id | latest ≤ cutoff per brand; 434 → 433 |
| h_opportunities / h_opp_history | Partner opportunities / Opportunity history | opportunity_id / history_id | 230 → 228; value fields are not cash |
| h_activations | Sponsor activations | activation_id | |
| h_import_log | — | — | raw/unique/duplicate counts per sheet |

## Active (editable, simulated) — tables `a_*`
a_team, a_campaigns, a_sponsors (qualification scores s_*), a_contacts, a_interactions (introductions/enquiries/referrals feed experiments), a_opportunities (+ a_stage_history), a_payments, a_receipts (`verified`), a_agencies, a_talent, a_commission_payments, a_planned_expenses, a_inkind, a_experiments, a_decisions, a_tasks, a_expenditures, a_scenarios. Every row has `simulated=1`. Settings (as-of date, target case, commission default, stage probabilities) live in `meta`.

Stable IDs: `OPP-0001`, `PAY-0001`, `RCP-0001`, `TSK-0001`, `SPN-0001`, `CMP-01`, `AGY-0001`, `TAL-0001`, `INK-0001`, `DEC-0001`, `SCN-0001`.

## Where each table appears in the UI
* Overview: a_opportunities, a_receipts, a_payments, a_inkind, a_campaigns (all derived on read)
* Sponsors: a_sponsors, a_contacts, a_interactions, a_opportunities, a_stage_history, a_payments
* Growth Strategies: a_campaigns, a_experiments, a_decisions, a_expenditures, a_agencies, a_talent
* Revenue: a_payments, a_receipts, a_agencies, a_commission_payments, a_inkind, a_planned_expenses, a_scenarios
* Action Center: a_tasks (+ insights computed on read)
* Historical Analysis: h_* only

## Storage
The same 31 tables exist in SQLite (local) and PostgreSQL (production). Types: `TEXT` (IDs, ISO dates/timestamps), `INTEGER` (flags 0/1, counts, ranks), `REAL`/`DOUBLE PRECISION` (rupee amounts). `a_stage_history.id` is the only auto-increment column. The `meta` table stores settings and the one-time flags `historical_imported` and `active_seeded`.

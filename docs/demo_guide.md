# SponsorOS — 3-minute interview demo

Open the app (locally `./start.sh` → http://localhost:8000, or your Railway URL). It opens on **Overview**, at simulated **Day 35 of 90**.
Tip: if you want a clean demo state, go to *Data & Methodology → Reset simulated demo workspace* first.

| # | Where to click | What to show | What to say (plain language) | Business outcome |
|---|---|---|---|---|
| 1 · 40s | **Overview** | The 4 cards: cash collected **₹2.90L**, base target **₹28.05L**, projected **₹22.12L**, shortfall **₹5.93L**. The red "Off track" bar and the funnel. | "We are on day 35. Only money that has actually arrived counts. If deals close at our assumed rates we land at about ₹22L — 79% of target. Our alarm rings below 90%, and the funnel shows the weak step is turning prospects into conversations." | The head of marketing knows in 30 seconds whether we are on track and where the problem is. |
| 2 · 30s | **Historical Analysis** (lower sidebar) | 4 cards (20 cash deals, ₹20L, ₹1L average, cash received **N/A**) and *Key findings*. | "Last year's data shows trusted channels — introductions, creator referrals, the interest form — produced every confirmed deal. Cold email, LinkedIn and old-lead revival produced 33 deals and zero confirmations. That is why my five bets are built on trusted networks. Note: the data has no payment records, so confirmed value is not cash." | Shows the strategy is evidence-based. |
| 3 · 40s | **Growth Strategies** → click row **2. Aggregators** | Decision column (Change), then the expanded detail: BrandBridge **Scale** (9 qualified), Sponsorly India **Stop** (1 qualified in 14 days). Thresholds badge: Scale ≥5, Change 2–4, Stop 0–1. | "Each strategy is a small test with numbers decided in advance. One agency delivered 9 qualified leads — keep it. The other delivered 1 in its first 14 days — below our stop line, so we replace it. We don't kill the whole strategy because of one weak partner, so the strategy decision is 'Change'." | Decisions come from pre-agreed rules, not opinions. |
| 4 · 25s | **Action Center** → on "Sponsorly India: STOP" click **Create task** | The prefilled form (title, owner, deadline, priority) → **Confirm & create task**. It appears under Tasks. | "The system suggests the action, but a person confirms it and assigns an owner and a deadline. Nothing is created without confirmation." | Insight turns into accountable execution. |
| 5 · 30s | **Revenue → Collections** → **Record a payment received** | Pick an aggregator deal, ₹50,000, keep *Verified* ticked → Record. Return to Overview: cash ₹2.90L → **₹3.40L**. | "When the bank confirms money, finance records it. Cash goes up, money still owed goes down, and the agency's 12.5% commission is calculated only on money actually received." | One source of truth for cash. |
| 6 · 25s | **Revenue → Revenue Planner** | Base preset **₹28.05L**, click Stretch preset **₹47.25L**; the base-vs-stretch table. | "This is my Slide 1 model: prospects × conversion rates × average deal × share collected before the festival. Base is 30 deals at ₹1.10L with 85% collected; stretch is 42 deals at ₹1.25L with 90%." | Targets are transparent and testable. |

## Interview explanation (non-technical)

**Problem.** A college festival needs sponsorship *cash in the bank before the festival*, with a small team, a ₹1.5L budget and 90 days. Teams usually track promises, not money, and decide on gut feel.

**Why the product is useful.** SponsorOS answers five questions every day: *Are we on track? Which sponsors should we prioritize? Which strategies are working? How much is collected vs pending? What should we do next?*

**How the original data informed the strategy.** The CampusFest 2025 dataset showed trusted channels converted and cold outreach did not (33 deals, 0 confirmed), deals averaged ₹1L (max ₹2L) and took ~10 days to confirm. That shaped the five bets, the deal-size assumptions and the 14-day "stalled deal" rule. In-kind confirmations existed but are not cash, so in-kind became a separate cost-saving strategy.

**How it measures performance.** Only verified receipts count as cash. The funnel compares actual progress with the plan; the projection adds expected cash from signed and open deals, weighted by how likely each is to close.

**How it recommends decisions.** Each strategy has a leading indicator and pre-set scale/change/stop thresholds from Slide 3, applied only after the review date and with enough data. Campaign-wide alarms flag forecast shortfalls, stalled deals, overdue payments, overspending and late in-kind deliveries. These are fixed business rules — not AI.

**How the team executes.** Any recommendation becomes a task with an owner, deadline and priority after a person confirms it. Payments, deal stages and spend are recorded in the app and every number updates immediately.

**Assumptions and limitations.** The live campaign is simulated demonstration data. Close probabilities, the collection curve, minimum sample sizes and priority-score bands are planning assumptions. The historical data is fictional and has no payment records. The embedded AI copilot from the assignment is **not built yet**; the data services are ready for it.

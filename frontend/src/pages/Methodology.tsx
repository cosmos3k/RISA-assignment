import { useState } from "react";
import { useApp, useData } from "../hooks/useApp";
import { api } from "../services/api";
import { Badge, Button, Card, ErrorBox, Loading, Notice, PageHeader } from "../components/shared/ui";
import { Modal } from "../components/shared/Modal";
import { Input } from "../components/forms/Fields";
import { DataTable } from "../components/shared/DataTable";
import { lakh, num, pct, rupees } from "../utils/format";
import { Row } from "../types";

export default function Methodology() {
  const { data, loading, error, reload } = useData<Row>("/api/methodology");
  const { bump } = useApp();
  const [reset, setReset] = useState(false); const [txt, setTxt] = useState(""); const [msg, setMsg] = useState<string | null>(null);
  if (loading) return <Loading />; if (error || !data) return <ErrorBox error={error ?? "?"} onRetry={reload} />;
  const cfg = data.config, k = data.historical_kpis, b = cfg.historical_benchmarks_slide;
  const checks = [
    ["Prospects (brands)", b.prospects, data.counts.h_brands, "count"], ["Conversations (positive-reply brands)", b.conversations, null, "count"], ["Cash proposals", b.cash_proposals, null, "count"],
    ["Confirmed cash deals", b.confirmed_cash_deals, k.confirmed_cash_deals, "count"], ["Confirmed cash-type value", b.confirmed_cash_value_inr, k.confirmed_cash_value_inr, "inr"],
    ["Average confirmed cash deal", b.avg_confirmed_cash_deal_inr, k.avg_confirmed_cash_deal_inr, "inr"], ["Maximum confirmed cash deal", b.max_confirmed_cash_deal_inr, k.max_confirmed_cash_deal_inr, "inr"],
    ["Median opportunity → confirmation (days)", b.median_cycle_days, k.median_confirmation_days, "days"], ["Campaign window (days)", b.window_days, k.window_days, "count"],
  ];
  return (
    <div className="space-y-4">
      <PageHeader title="Data & methodology" subtitle="How the numbers are built, what is sourced vs assumed, and known limitations." />
      <Card title="1 · Source data and import summary" subtitle="data/raw/Sponsor Dataset.xlsx — preserved unchanged. All worksheets imported into read-only historical tables." pad={false}>
        <DataTable rows={data.validation.map((v: Row) => ({ ...v, id: v.sheet }))} cols={[
          { key: "s", header: "Worksheet", render: (v) => v.sheet }, { key: "r", header: "Raw rows", align: "right", render: (v) => v.raw_rows }, { key: "u", header: "Unique after de-dup", align: "right", render: (v) => v.unique_rows },
          { key: "d", header: "Duplicates removed", align: "right", render: (v) => v.duplicates_removed }, { key: "e", header: "Expected raw", align: "right", render: (v) => v.expected_raw ?? "—" },
          { key: "m", header: "Matches expectation", render: (v) => (v.raw_matches_expected === null ? "—" : <Badge tone={v.raw_matches_expected ? "green" : "terracotta"}>{v.raw_matches_expected ? "yes" : "DIFF"}</Badge>) },
        ]} />
      </Card>
      <Card title="2 · Slide benchmarks vs values recalculated from the workbook" subtitle="Nothing is hardcoded in the dashboard; this table is the audit of the Slide-1 'historical benchmark' line.">
        <table><thead><tr><th>Benchmark</th><th style={{ textAlign: "right" }}>Slide</th><th style={{ textAlign: "right" }}>Recalculated</th><th>Note</th></tr></thead><tbody>
          {checks.map(([l, s, r, t]: any) => <tr key={l} className="row"><td>{l}</td><td className="text-right num">{t === "inr" ? rupees(s) : s}</td><td className="text-right num">{r === null ? "see Overview funnel" : t === "inr" ? rupees(r) : r}</td><td>{r === null ? <span className="text-stone">brand-level (positive replies) / opportunity-level (proposal+ cash)</span> : Math.abs(s - r) < (t === "days" ? 0.1 : 0.5) ? <Badge tone="green">matches</Badge> : <Badge tone="amber">differs</Badge>}</td></tr>)}
        </tbody></table>
        <div className="mt-3 text-[12.5px] space-y-1.5">
          <p><b>Documented discrepancy:</b> across all support types the workbook has <b>{k.confirmed_partnerships_all} confirmed partnerships</b> ({k.confirmed_cash_deals} cash + {k.confirmed_inkind_deals} in-kind, in-kind value {rupees(k.confirmed_inkind_value_inr)}). The slide's "20 cash deals / ₹20L" is the cash-type subset. Per-campaign "confirmed" counts in the preliminary notes (e.g. Warm Partner Introductions 8) include in-kind; cash-only counts are shown separately in Campaigns.</p>
          <p><b>Deprioritized channels:</b> Brand Discovery Email + Brand Leader LinkedIn + Past Conversation Revival → {data.deprioritized_check.opportunities} opportunities, {data.deprioritized_check.confirmed} confirmed ({data.deprioritized_check.verified ? "verified" : "NOT verified"}).</p>
        </div>
      </Card>
      <div className="grid grid-cols-2 gap-4">
        <Card title="3 · Historical snapshot methodology">
          <ul className="list-disc pl-5 text-[12.5px] space-y-1">
            <li>A selected date = end of that day in Asia/Kolkata; all source timestamps are IST (+05:30).</li>
            <li>Histories are full-state versions: the <b>latest version ≤ cutoff</b> per entity is used; states are never summed. Repeated opportunity-history rows are never counted as separate deals.</li>
            <li>Nothing after the cutoff leaks into earlier snapshots (replies, stages, qualifications, values).</li>
            <li>Rows with identical IDs are import retries and are de-duplicated (interactions 953→950, qualification 434→433, opportunity history 230→228).</li>
            <li>Brands, contacts, interactions and opportunities are distinct entities with stable keys; repeated outreach is not a new brand.</li>
            <li>Confirmed value ≠ cash received. Cash receipts are not in the workbook, so they are <b>N/A</b>, never zero.</li>
          </ul>
        </Card>
        <Card title="4 · Historical vs simulated data">
          <ul className="list-disc pl-5 text-[12.5px] space-y-1">
            <li><b>Historical — CampusFest 2025:</b> the supplied workbook, immutable (<code>h_*</code> tables). No write endpoints exist.</li>
            <li><b>Active — CampusFest Mumbai (default):</b> a simulated operating workspace (<code>a_*</code> tables) built from the 3-slide strategy, positioned at Day 35 of 90 using a configurable simulated "today", never the computer clock. It powers Overview, Sponsors, Growth Strategies, Revenue and Action Center.</li><li><b>Historical Analysis</b> (lower sidebar) is the only page that reads the workbook.</li>
            <li>Every active record is flagged <i>simulated</i>. Historical confirmed value is never combined with simulated receipts. A few historical brand names are reused in the simulation with an explicit source reference.</li>
            <li>The historical reimport (<code>scripts/import_data.py</code>) replaces only <code>h_*</code> tables and cannot touch active records.</li>
          </ul>
        </Card>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <Card title="5 · Metric definitions">
          <ul className="list-disc pl-5 text-[12.5px] space-y-1">
            <li><b>Gross cash collected</b> = Σ verified receipts dated ≤ as-of date and &lt; festival opening.</li>
            <li><b>Signed value</b> = Σ signed <i>cash</i> opportunities (excludes in-kind). <b>Outstanding</b> = signed − verified receipts.</li>
            <li><b>Net cash</b> = gross − commission accrued on attributable verified receipts (paid shown separately).</li>
            <li><b>Funnel</b>: prospects = cash-pursuit sponsors; conversations = sponsors with a cash opportunity ever at Discovery+; proposals = cash opportunities ever at Proposal+; signed = cash opportunities currently signed.</li>
            <li><b>Qualified opportunity</b> = reached Discovery or later (auto-dated) or explicitly marked qualified.</li>
            <li><b>In-kind savings</b> = validated replacement value capped at the planned expense it replaces; committed (usable, confirmed) vs realized (delivered). Never cash.</li>
            <li>Zero denominators return N/A, not 0.</li>
          </ul>
        </Card>
        <Card title="6 · Forecast methodology">
          <ul className="list-disc pl-5 text-[12.5px] space-y-1">
            <li><b>Forecast</b> = verified cash to date + signed outstanding × collection rate + Σ open cash value × stage probability × collection rate.</li>
            <li>Stage probabilities (editable in Growth Planner): {cfg.pipeline_stages.filter((s: Row) => s.order >= 0).map((s: Row) => `${s.label} ${Math.round(s.probability * 100)}%`).join(" · ")}. Lost/Withdrawn 0%. These are proposed assumptions, not historical rates.</li>
            <li>Cash already received is never re-counted; deals and payments expected on/after festival opening are excluded; in-kind is excluded.</li>
            <li>Planned collection curve (assumption): {cfg.forecast.collection_curve.map((p: number[]) => `Day ${p[0]}: ${Math.round(p[1] * 100)}%`).join(" · ")}.</li>
            <li>Each opportunity has one primary acquisition campaign (financial credit); assists are informational.</li>
          </ul>
        </Card>
      </div>
      <Card title="7 · Financial model and prioritization">
        <div className="grid grid-cols-2 gap-5 text-[12.5px]">
          <div>
            <p className="mb-1"><b>Expected cash = prospects × conversation × proposal × signing × avg deal × collection rate</b>, using exact stage-count ratios.</p>
            <table><thead><tr><th>Case</th><th style={{ textAlign: "right" }}>Prospects→Signed</th><th style={{ textAlign: "right" }}>Avg deal</th><th style={{ textAlign: "right" }}>Collection</th><th style={{ textAlign: "right" }}>Cash</th></tr></thead><tbody>
              {(["base", "stretch"] as const).map((c) => <tr key={c} className="row"><td>{c}</td><td className="text-right num">{cfg.cases[c].prospects}→{cfg.cases[c].conversations}→{cfg.cases[c].proposals}→{cfg.cases[c].signed_deals}</td><td className="text-right num">{rupees(cfg.cases[c].avg_deal_inr)}</td><td className="text-right num">{pct(cfg.cases[c].collection_rate, 0)}</td><td className="text-right num"><b>{lakh(cfg.cases[c].target_cash_inr)}</b></td></tr>)}</tbody></table>
            <p className="mt-2 text-stone">Cash targets exclude in-kind and are gross of commission. The four cash bets reconcile exactly to the totals; in-kind (₹3L / ₹5L) is separate. Direct budget ₹1.5L; commission (default {pct(cfg.budget.commission_default_rate)}, range 10–15%) is separate.</p>
          </div>
          <div>
            <p className="mb-1"><b>Prioritization:</b> {cfg.prioritization.criteria.map((c: Row) => `${c.label} ${Math.round(c.weight * 100)}%`).join(" · ")}. {cfg.prioritization.note}</p>
            <p className="mb-1"><b>Why in-kind is ranked #3 despite not being cash:</b> it substitutes genuine planned expenditure, protecting festival working capital (the secondary objective), is fast to realize and low-cost (₹20K) — but it cannot raise the cash KPI, so it ranks below the two highest-confidence cash bets and is tracked separately.</p>
            <p><b>Why cold email, standalone LinkedIn and dormant-lead revival were deprioritized:</b> in CampusFest 2025 they produced 33 opportunities and 0 confirmed partnerships (association, not proof of causation). They are kept as low-cost supporting channels (shared ₹30K contingency) rather than primary bets.</p>
          </div>
        </div>
      </Card>
      <Card title="8 · Experimentation thresholds (Slide 3)" pad={false}>
        <DataTable rows={Object.entries(cfg.experiments).filter(([k]) => k !== "sample_note").map(([k, v]: any) => ({ id: k, k, ...v }))} cols={[
          { key: "k", header: "Bet", render: (e) => <b>{cfg.campaigns.find((c: Row) => c.key === e.k)?.name}</b> }, { key: "m", header: "Metric", render: (e) => e.metric },
          { key: "s", header: "Scale", render: (e) => (e.unit === "ratio" ? `≥ ${e.scale_min * 100}%` : `≥ ${e.scale_min}`) }, { key: "c", header: "Change", render: (e) => (e.unit === "ratio" ? `${e.change_min * 100}% to <${e.scale_min * 100}%` : `${e.change_min}–${e.scale_min - 1}`) },
          { key: "x", header: "Stop", render: (e) => (e.unit === "ratio" ? `< ${e.change_min * 100}%` : `< ${e.change_min}`) }, { key: "r", header: "Review / window", render: (e) => (e.review_day ? `Day ${e.review_day}` : `${e.window_days} days per partner`) },
          { key: "n", header: "Min sample (assumption)", render: (e) => (e.min_sample_note ? e.min_sample_note : e.maturity_days ? `${e.min_sample} qualified items matured ${e.maturity_days}+ days` : `${e.min_sample} per partner`) },
        ]} />
        <div className="p-3 text-[12.5px] text-stone">Guardrails: pipeline health (forecast &lt; 90% of base), deal velocity (&gt;14 days in a stage), payment realization (overdue / at risk), plus budget overspend, in-kind delivery, commission ceiling (15%), missing next actions and insufficient pilot observations. {cfg.experiments.sample_note}</div>
      </Card>
      <Card title="9 · Known limitations">
        <ul className="list-disc pl-5 text-[12.5px] space-y-1">
          <li>Historical data is synthetic (fictional brands) and has no payment/receipt records; historical funnel stages mix brand- and opportunity-level counts.</li>
          <li>Active-campaign data is a simulation; stage probabilities, collection curve, minimum sample sizes and qualification bands are planning assumptions.</li>
          <li>"Performance Insights" recommendations are deterministic rules, not AI. The separate <b>Ask AI</b> copilot (Google Gemini) only answers from tool calls into live SponsorOS data; it can mis-summarize, so check the evidence chips. It runs on a free-tier API key, so answers can be slow or briefly unavailable when Google is busy.</li>
          <li>No user accounts: one shared evaluator access code protects every change and the AI on a public deployment (dashboards stay readable). Production data lives in Supabase PostgreSQL; free tiers sleep or pause when idle.</li>
        </ul>
      </Card>
      <Card title="10 · The AI Growth Copilot (Ask AI)">
        <ul className="list-disc pl-5 text-[12.5px] space-y-1">
          <li><b>How it works:</b> your question goes to the SponsorOS server, which asks Google Gemini. Gemini cannot see the database; it can only call fixed, read-only tools (overview, funnel, strategies, experiments, sponsors, payments, agencies, tasks, forecast, budget, in-kind, insights, history, what-if scenarios). Each tool reuses the same calculations as the dashboards, and every figure in an answer comes from a tool result.</li>
          <li><b>Safety:</b> it can never change a payment, deal stage, budget or task. It can only <i>propose</i> a task; a card appears and nothing is saved until you press Confirm. Duplicate tasks are blocked. Contact details are never sent to the AI. The API key stays on the server.</li>
          <li><b>Labels:</b> answers distinguish historical data, the simulated campaign, forecasts and hypothetical scenarios. If the data cannot answer, it says so.</li>
        </ul>
      </Card>
      <Card title="11 · Updating the strategy" >
        <p className="text-[12.5px]">Edit <code>data/config/strategy.json</code> (targets, funnel cases, packages, qualification weights, stage probabilities, experiment thresholds, guardrails). Runtime rules and thresholds are read on every request. Campaign owners/targets/budgets are <b>copied into the database on first init</b> and are then user-editable, so config edits never silently overwrite your changes; use <code>POST /api/active/campaigns/sync-from-config</code> to add new campaigns only, or reset the demo workspace to re-initialize from the config.</p>
        <div className="mt-3 flex items-center gap-3"><Button variant="danger" onClick={() => setReset(true)}>Reset simulated demo workspace…</Button><span className="text-[12px] text-stone">Wipes active/simulated records only. Historical data is untouched. Never runs automatically.</span></div>
        {msg && <div className="mt-2"><Notice tone="green">{msg}</Notice></div>}
      </Card>
      {reset && <Modal title="Reset simulated workspace" onClose={() => setReset(false)} footer={<><Button onClick={() => setReset(false)}>Cancel</Button><Button variant="danger" disabled={txt !== "RESET"} onClick={async () => { await api.post("/api/active/reset-demo", { confirm: "RESET" }); bump(); setReset(false); setTxt(""); setMsg("Simulated workspace reset to the seeded Day-35 demonstration state."); }}>Reset</Button></>}>
        <p className="mb-2 text-[13px]">This deletes all edits you made in the active workspace (opportunities, payments, tasks, scenarios…) and re-seeds the deterministic demo. Type <b>RESET</b> to confirm.</p><Input value={txt} onChange={(e) => setTxt(e.target.value)} />
      </Modal>}
    </div>
  );
}

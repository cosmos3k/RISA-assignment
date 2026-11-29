import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Plus, RotateCcw, Save, Trash2 } from "lucide-react";
import { useApp, useData } from "../hooks/useApp";
import { api } from "../services/api";
import { Badge, Button, Card, Disclosure, ErrorBox, Loading, Notice, PageHeader, StatusBadge, Tabs } from "../components/shared/ui";
import { Kpi } from "../components/dashboard/Kpi";
import { DataTable } from "../components/shared/DataTable";
import { Field, Input, Select } from "../components/forms/Fields";
import { AgencyForm, CommPayForm, InKind, InKindForm, PaymentModal, QuickReceiptForm, ScheduleForm } from "../components/revenue/FinanceForms";
import { fmtDate, lakh, pct, rupees } from "../utils/format";
import { Row } from "../types";

export default function Revenue() {
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") === "planner" ? "planner" : "collections";
  return (
    <div className="space-y-4 max-w-[1280px]">
      <PageHeader title="How much money have we collected, and how much is pending?" subtitle="Only money that has actually arrived and been verified counts as cash. Signed contracts and scheduled payments are tracked separately." />
      <Tabs value={tab} onChange={(k) => setSp(k === "planner" ? { tab: k } : {})} tabs={[{ key: "collections", label: "Collections" }, { key: "planner", label: "Revenue Planner" }]} />
      {tab === "collections" ? <Collections /> : <Planner />}
    </div>
  );
}

function Collections() {
  const [sp, setSp] = useSearchParams();
  const { data, loading, error, reload } = useData<Row>("/api/active/finance");
  const [filter, setFilter] = useState("all");
  const [pay, setPay] = useState<Row | null>(null);
  const [form, setForm] = useState<string | null>(sp.get("action") === "receipt" ? "receipt" : null);
  useEffect(() => { if (sp.get("action")) setSp({}, { replace: true }); }, []);
  if (loading) return <Loading label="Loading collections…" />;
  if (error || !data) return <ErrorBox error={error ?? "No data"} onRetry={reload} />;
  const s = data.summary;
  const pays: Row[] = data.payments.filter((p: Row) => filter === "all" || (filter === "overdue" && p.overdue) || (filter === "upcoming" && !p.overdue && p.status !== "paid" && !p.due_after_festival) || (filter === "risk" && p.at_risk) || (filter === "verify" && p.status === "pending_verification") || (filter === "paid" && p.status === "paid"));
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-4 gap-3">
        <Kpi emphasis label="Cash collected (verified)" value={lakh(s.gross_verified_cash)} sub="received before the festival" info="Sum of receipts marked verified, dated on/before the simulated today and before festival day." />
        <Kpi label="Signed cash sponsorships" value={lakh(s.signed_cash_value)} sub="contract value — not yet cash" />
        <Kpi label="Still to collect" value={lakh(s.outstanding_receivables)} tone={s.overdue_payment_count ? "warn" : undefined} sub={s.overdue_payment_count ? <span className="text-terracotta">{s.overdue_payment_count} payments overdue · {lakh(s.overdue_amount)}</span> : "nothing overdue"} info="Signed cash value minus verified receipts." />
        <Kpi label="Net cash after agency commission" value={lakh(s.net_cash_after_commission)} sub={`commission ${rupees(s.commission_accrued)} (${rupees(s.commission_paid)} paid)`} info="Agencies earn commission only on verified cash they brought in — never on proposed or signed value." />
      </div>
      <div className="flex items-center gap-3 flex-wrap">
        <Badge tone="amber">In-kind savings — not cash</Badge>
        <span className="text-[12.5px]"><b>{rupees(s.inkind_realized)}</b> of planned spending actually avoided (delivered) · {rupees(s.inkind_committed)} committed</span>
        <div className="ml-auto flex gap-2"><Button onClick={() => setForm("schedule")}><Plus size={13} />Schedule a payment</Button><Button variant="primary" onClick={() => setForm("receipt")}><Plus size={13} />Record a payment received</Button></div>
      </div>

      <Card pad={false} title="Payments" subtitle="Click a payment to see receipts, record a partial or full payment, or verify it"
        actions={<Select value={filter} onChange={setFilter} className="!w-[200px] !py-1" options={[{ value: "all", label: "All payments" }, { value: "overdue", label: "Overdue" }, { value: "upcoming", label: "Upcoming" }, { value: "verify", label: "Awaiting verification" }, { value: "risk", label: "At risk of missing festival" }, { value: "paid", label: "Paid" }]} />}>
        <DataTable rows={pays} onRowClick={setPay} maxHeight="440px" empty="No payments match this filter." cols={[
          { key: "s", header: "Sponsor", render: (p) => <div><b>{p.sponsor}</b><div className="text-[11.5px] text-stone">{p.campaign}</div></div> },
          { key: "n", header: "Instalment", render: (p) => <span className="text-[12.5px]">{p.note}</span> },
          { key: "a", header: "Amount due", align: "right", render: (p) => rupees(p.scheduled_amount) },
          { key: "d", header: "Due date", render: (p) => <span className={p.overdue ? "text-terracotta font-medium" : p.due_after_festival ? "text-[#8a6420]" : ""}>{fmtDate(p.due_date)}{p.overdue ? ` · ${p.days_overdue}d late` : p.due_after_festival ? " · after festival" : ""}</span> },
          { key: "vr", header: "Verified received", align: "right", render: (p) => rupees(p.verified_received) },
          { key: "st", header: "Status", render: (p) => <StatusBadge value={p.status} label={p.status === "pending_verification" ? "Awaiting verification" : undefined} /> },
          { key: "rd", header: "Last receipt", render: (p) => fmtDate(p.last_receipt_date) },
        ]} />
      </Card>

      <Disclosure title="Agency commissions" hint={`${data.agencies.length} agencies · ${rupees(s.commission_accrued)} accrued`}>
        <div className="flex gap-2 mb-2"><Button size="sm" onClick={() => setForm("agency")}>Add agency</Button><Button size="sm" onClick={() => setForm("commpay")}>Record commission paid</Button></div>
        <DataTable rows={data.agencies} cols={[
          { key: "n", header: "Agency", render: (a) => <b>{a.name}</b> }, { key: "r", header: "Rate", align: "right", render: (a) => pct(a.rate) },
          { key: "v", header: "Verified cash they brought", align: "right", render: (a) => rupees(a.attributable_verified) }, { key: "ac", header: "Commission owed", align: "right", render: (a) => rupees(a.accrued) },
          { key: "p", header: "Paid", align: "right", render: (a) => rupees(a.paid) }, { key: "nc", header: "Net cash to festival", align: "right", render: (a) => rupees(a.net_cash) },
          { key: "f", header: "Checks", render: (a) => a.duplicate_attribution_flag ? <Badge tone="terracotta">duplicate attribution</Badge> : a.rate > 0.15 ? <Badge tone="terracotta">commission above 15%</Badge> : <Badge tone="green">ok</Badge> },
        ]} />
      </Disclosure>
      <details open={sp.get("section") === "inkind"} className="group bg-surface border border-line rounded-md">
        <summary className="cursor-pointer list-none px-4 py-2.5 flex items-center gap-2"><span className="text-stone group-open:rotate-90 transition-transform">▸</span><span className="font-semibold text-[13.5px]">In-kind savings tracker</span><span className="text-[12px] text-stone">barter commitments, delivery deadlines, expenditure avoided</span></summary>
        <div className="px-4 pb-4"><InKind data={data} onAdd={() => setForm("inkind")} /></div>
      </details>
      <Disclosure title="More financial detail" hint="expected collections, spend, net after spend">
        <div className="grid grid-cols-4 gap-3">
          <Kpi label="Expected further collections" value={lakh(data.forecast.expected_remaining)} sub="forecast — not received" />
          <Kpi label="Direct campaign spend" value={lakh(s.direct_campaign_spend)} sub="of ₹1.5L budget" />
          <Kpi label="Net after commission and spend" value={lakh(s.net_cash_after_commission_and_spend)} />
          <Kpi label="Signed but not yet scheduled" value={lakh(s.unscheduled_signed_value)} />
        </div>
        <p className="text-[12px] text-stone mt-2">{data.rule}</p>
      </Disclosure>

      {pay && <PaymentModal id={pay.id} onClose={() => setPay(null)} />}
      {form === "schedule" && <ScheduleForm data={data} onClose={() => setForm(null)} />}
      {form === "receipt" && <QuickReceiptForm data={data} onClose={() => setForm(null)} />}
      {form === "agency" && <AgencyForm onClose={() => setForm(null)} />}
      {form === "commpay" && <CommPayForm data={data} onClose={() => setForm(null)} />}
      {form === "inkind" && <InKindForm data={data} onClose={() => setForm(null)} />}
    </div>
  );
}

const pct4 = (v: number) => Number((v * 100).toFixed(4));
function Planner() {
  const { bump, settings, updateSettings } = useApp();
  const { data: presets, error } = useData<Row>("/api/planner/presets");
  const { data: saved, reload } = useData<Row[]>("/api/planner/scenarios");
  const [inputs, setInputs] = useState<Row | null>(null);
  const [label, setLabel] = useState("Base case");
  const [res, setRes] = useState<Row | null>(null);
  const [cmp, setCmp] = useState<Row | null>(null);
  const [name, setName] = useState(""); const [err, setErr] = useState<string | null>(null);
  const seq = useRef(0);
  useEffect(() => { if (presets && !inputs) setInputs(presets.base); }, [presets]);
  useEffect(() => { if (presets) Promise.all([api.post("/api/planner/calc", presets.base), api.post("/api/planner/calc", presets.stretch)]).then(([b, s]) => setCmp({ base: b, stretch: s })).catch(() => {}); }, [presets]);
  useEffect(() => {
    if (!inputs) return;
    const my = ++seq.current;
    const t = setTimeout(() => api.post("/api/planner/calc", inputs).then((r) => { if (my === seq.current) { setRes(r); setErr(null); } }).catch((e) => setErr(e.message)), 120);
    return () => clearTimeout(t);
  }, [inputs]);
  if (error) return <ErrorBox error={error} />;
  if (!inputs || !presets) return <Loading />;
  const set = (k: string, v: number) => { setInputs({ ...inputs, [k]: v }); setLabel("Custom scenario"); };
  const pctField = (k: string, l: string, hint?: string) => <Field label={`${l} (%)`} hint={hint}><Input type="number" step="0.01" min={0} max={100} value={pct4(inputs[k])} onChange={(e) => set(k, Math.min(1, Math.max(0, parseFloat(e.target.value || "0") / 100)))} /></Field>;
  const numField = (k: string, l: string, hint?: string) => <Field label={l} hint={hint}><Input type="number" min={0} value={inputs[k]} onChange={(e) => set(k, Math.max(0, parseFloat(e.target.value || "0")))} /></Field>;
  const load = (p: Row, l: string) => { setInputs(p); setLabel(l); };
  const gap = (g: number) => (g > 0.005 ? <span className="text-terracotta">{rupees(g)} short</span> : g < -0.005 ? <span className="text-forest">{rupees(-g)} above</span> : <span className="text-forest">exactly on target</span>);
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 flex-wrap">
        <span className="text-[12.5px] text-stone">Scenario: <b className="text-ink">{label}</b></span>
        <Button onClick={() => load(presets.base, "Base case")}>Base case preset</Button>
        <Button onClick={() => load(presets.stretch, "Stretch case")}>Stretch case preset</Button>
        <Button variant="ghost" onClick={() => load(label.startsWith("Stretch") ? presets.stretch : presets.base, label.startsWith("Stretch") ? "Stretch case" : "Base case")}><RotateCcw size={13} />Reset</Button>
        <span className="text-[12px] text-stone ml-2">Formula: prospects × conversation % × proposal % × signing % × average deal × collection %</span>
      </div>
      {err && <Notice tone="terracotta">{err}</Notice>}
      <div className="grid grid-cols-5 gap-4">
        <Card className="col-span-2" title="Inputs" subtitle="Change any number — results update instantly">
          <div className="grid grid-cols-2 gap-3">
            {numField("prospects", "Sponsor prospects")}{numField("avg_deal_inr", "Average deal size (₹)")}
            {pctField("prospect_to_conversation", "Prospect → conversation")}{pctField("conversation_to_proposal", "Conversation → proposal")}
            {pctField("proposal_to_signed", "Proposal → signed")}{pctField("collection_rate", "Collected before festival")}
          </div>
          <p className="text-[11.5px] text-stone mt-2">Presets use the exact stage counts from the presentation (e.g. 100 of 240 = 41.6667%), so they reproduce ₹28.05L and ₹47.25L exactly.</p>
        </Card>
        <div className="col-span-3 space-y-4">
          {res && <div className="grid grid-cols-4 gap-3">
            <Kpi label="Expected signed deals" value={res.expected_signed_deals} sub={`${res.expected_conversations} conversations · ${res.expected_proposals} proposals`} />
            <Kpi label="Signed sponsorship value" value={lakh(res.expected_signed_value)} sub={rupees(res.expected_signed_value)} />
            <Kpi emphasis label="Expected cash collected" value={lakh(res.expected_gross_cash)} sub={rupees(res.expected_gross_cash)} />
            <Kpi label="Gap to base target" value={res.gap_to_base > 0.005 ? lakh(res.gap_to_base) : "None"} tone={res.gap_to_base > 0.005 ? "bad" : "good"} sub={<>vs stretch: {gap(res.gap_to_stretch)}</>} />
          </div>}
          {cmp && <Card title="Base vs stretch case" subtitle="From the strategy presentation (Slide 1)">
            <table><thead><tr><th /><th style={{ textAlign: "right" }}>Base</th><th style={{ textAlign: "right" }}>Stretch</th></tr></thead><tbody>
              {[["Prospects", presets.base.prospects, presets.stretch.prospects], ["Conversations", cmp.base.expected_conversations, cmp.stretch.expected_conversations], ["Customized proposals", cmp.base.expected_proposals, cmp.stretch.expected_proposals],
                ["Signed cash deals", cmp.base.expected_signed_deals, cmp.stretch.expected_signed_deals], ["Average deal", rupees(presets.base.avg_deal_inr), rupees(presets.stretch.avg_deal_inr)], ["Signed value", rupees(cmp.base.expected_signed_value), rupees(cmp.stretch.expected_signed_value)],
                ["Collected before festival", pct(presets.base.collection_rate, 0), pct(presets.stretch.collection_rate, 0)], ["Expected cash collected", <b key="b">{rupees(cmp.base.expected_gross_cash)}</b>, <b key="s">{rupees(cmp.stretch.expected_gross_cash)}</b>]].map(([l, b, s]: any) =>
                <tr key={l} className="row"><td>{l}</td><td className="text-right num">{b}</td><td className="text-right num">{s}</td></tr>)}
            </tbody></table>
          </Card>}
        </div>
      </div>
      <Disclosure title="Advanced assumptions" hint="budget, agency commission, aggregator share, forecast probabilities">
        <div className="grid grid-cols-3 gap-3 max-w-[720px]">
          {numField("direct_budget_inr", "Direct campaign budget (₹)")}{pctField("commission_rate", "Agency commission rate")}{pctField("aggregator_share", "Share of cash via agencies", "Commission applies only to this share")}
        </div>
        {res && <div className="text-[12.5px] mt-2">Agency commission: <b>{rupees(res.commission)}</b> on {rupees(res.aggregator_attributable_cash)} · net cash after commission <b>{rupees(res.net_cash_after_commission)}</b> · after budget <b>{rupees(res.net_cash_after_commission_and_budget)}</b></div>}
        {settings && <ForecastAssumptions settings={settings} onSave={updateSettings} />}
      </Disclosure>
      <Disclosure title={`Saved scenarios (${saved?.length ?? 0})`} hint="stored in the database; survive refresh and restart">
        <div className="flex gap-2 mb-3"><Input placeholder="Scenario name" value={name} onChange={(e) => setName(e.target.value)} className="!w-[240px]" />
          <Button variant="primary" disabled={!name} onClick={async () => { try { await api.post("/api/planner/scenarios", { name, inputs }); setName(""); reload(); bump(); } catch (e: any) { setErr(e.message); } }}><Save size={13} />Save current scenario</Button></div>
        {saved?.length ? <table><thead><tr><th>Name</th><th>Saved</th><th style={{ textAlign: "right" }}>Expected cash</th><th /></tr></thead><tbody>
          {saved.map((s) => <tr key={s.id} className="row"><td><b>{s.name}</b></td><td className="text-stone">{fmtDate(s.created_at)}</td><td className="text-right num">{rupees(s.results.expected_gross_cash)}</td>
            <td className="text-right"><Button size="sm" onClick={() => load(s.inputs, s.name)}>Load</Button> <Button size="sm" variant="danger" aria-label="Delete scenario" onClick={async () => { await api.del(`/api/planner/scenarios/${s.id}`); reload(); }}><Trash2 size={12} /></Button></td></tr>)}</tbody></table> : <div className="text-stone text-[12.5px]">No saved scenarios yet.</div>}
      </Disclosure>
    </div>
  );
}

function ForecastAssumptions({ settings, onSave }: { settings: Row; onSave: (p: Row) => Promise<void> }) {
  const { data: cfg } = useData<Row>("/api/config");
  const [p, setP] = useState<Row>(settings.stage_probabilities); const [err, setErr] = useState<string | null>(null); const [ok, setOk] = useState(false);
  if (!cfg) return null;
  return (
    <div className="mt-4 border-t border-line pt-3">
      <div className="font-semibold text-[13px]">Live forecast: chance each open deal closes, by stage</div>
      <div className="text-[12px] text-stone mb-2">Planning assumptions (not historical rates). Used by the projected cash on the Overview.</div>
      {err && <Notice tone="terracotta">{err}</Notice>}
      <div className="grid grid-cols-5 gap-3 max-w-[820px]">
        {cfg.pipeline_stages.filter((s: Row) => s.order >= 0 && s.key !== "signed").map((s: Row) => (
          <Field key={s.key} label={`${s.label} (%)`}><Input type="number" min={0} max={100} value={Math.round((p[s.key] ?? 0) * 100)} onChange={(e) => { setOk(false); setP({ ...p, [s.key]: Math.min(1, Math.max(0, parseFloat(e.target.value || "0") / 100)) }); }} /></Field>))}
      </div>
      <div className="mt-2 flex items-center gap-3"><Button size="sm" variant="primary" onClick={async () => { try { await onSave({ stage_probabilities: p }); setErr(null); setOk(true); } catch (e: any) { setErr(e.message); } }}>Apply</Button>{ok && <span className="text-forest text-[12px]">Applied — forecast recalculated.</span>}<span className="text-[11.5px] text-stone">Signed = 100%, lost/withdrawn = 0% (fixed)</span></div>
    </div>
  );
}

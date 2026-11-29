import { useEffect, useRef, useState } from "react";
import { RotateCcw, Save, Trash2 } from "lucide-react";
import { useApp, useData } from "../hooks/useApp";
import { api } from "../services/api";
import { Badge, Button, Card, ErrorBox, Loading, Notice, PageHeader } from "../components/shared/ui";
import { Field, Input } from "../components/forms/Fields";
import { Kpi } from "../components/dashboard/Kpi";
import { FunnelBars } from "../components/charts/charts";
import { fmtDate, lakh, num, rupees } from "../utils/format";
import { Row } from "../types";

const num4 = (v: number) => Number((v * 100).toFixed(4));
export default function Planner() {
  const { bump, mode, settings, updateSettings } = useApp();
  const { data: presets, error } = useData<Row>("/api/planner/presets");
  const { data: saved, reload } = useData<Row[]>("/api/planner/scenarios");
  const [inputs, setInputs] = useState<Row | null>(null);
  const [label, setLabel] = useState("Base case");
  const [res, setRes] = useState<Row | null>(null);
  const [name, setName] = useState(""); const [err, setErr] = useState<string | null>(null);
  const seq = useRef(0);
  useEffect(() => { if (presets && !inputs) setInputs(presets.base); }, [presets]);
  useEffect(() => {
    if (!inputs) return;
    const my = ++seq.current;
    const t = setTimeout(() => api.post("/api/planner/calc", inputs).then((r) => { if (my === seq.current) { setRes(r); setErr(null); } }).catch((e) => setErr(e.message)), 120);
    return () => clearTimeout(t);
  }, [inputs]);
  if (error) return <ErrorBox error={error} />;
  if (!inputs || !presets) return <Loading />;
  const set = (k: string, v: number) => { setInputs({ ...inputs, [k]: v }); setLabel("Custom scenario"); };
  const pctField = (k: string, label: string, hint?: string) => (
    <Field label={`${label} (%)`} hint={hint}><Input type="number" step="0.01" min={0} max={100} value={num4(inputs[k])} onChange={(e) => set(k, Math.min(1, Math.max(0, parseFloat(e.target.value || "0") / 100)))} /></Field>);
  const numField = (k: string, label: string, hint?: string) => (
    <Field label={label} hint={hint}><Input type="number" min={0} value={inputs[k]} onChange={(e) => set(k, Math.max(0, parseFloat(e.target.value || "0")))} /></Field>);
  const load = (p: Row, l: string) => { setInputs(p); setLabel(l); };
  const stages = res ? [
    { key: "p", label: "Prospects", actual: inputs.prospects, plan: 0 }, { key: "c", label: "Conversations", actual: res.expected_conversations, plan: 0 },
    { key: "r", label: "Customized proposals", actual: res.expected_proposals, plan: 0 }, { key: "s", label: "Signed cash deals", actual: res.expected_signed_deals, plan: 0 }] : [];
  const gap = (g: number) => (g > 0.005 ? <span className="text-terracotta">{rupees(g)} short</span> : g < -0.005 ? <span className="text-forest">{rupees(-g)} ahead</span> : <span className="text-forest">on target</span>);
  return (
    <div className="space-y-4">
      <PageHeader title="Growth planner" subtitle="What-if financial model from Slide 1. Full-campaign target model — distinct from the live current-pipeline forecast on the Overview." actions={<>
        <Button onClick={() => load(presets.base, "Base case")}>Base preset</Button><Button onClick={() => load(presets.stretch, "Stretch case")}>Stretch preset</Button>
        <Button onClick={() => load(label === "Stretch case" ? presets.stretch : presets.base, label === "Stretch case" ? "Stretch case" : "Base case")}><RotateCcw size={13} />Reset</Button></>} />
      {err && <Notice tone="terracotta">{err}</Notice>}
      <div className="grid grid-cols-5 gap-4">
        <Card className="col-span-2" title="Inputs" subtitle={<>Scenario: <b>{label}</b></>}>
          <div className="grid grid-cols-2 gap-3">
            {numField("prospects", "Sponsor prospects")}{numField("avg_deal_inr", "Average signed deal (₹)")}
            {pctField("prospect_to_conversation", "Prospect → conversation", "Base 100/240 (41.7% shown rounded)")}{pctField("conversation_to_proposal", "Conversation → proposal")}
            {pctField("proposal_to_signed", "Proposal → signed")}{pctField("collection_rate", "Pre-festival collection rate")}
            {numField("direct_budget_inr", "Direct campaign budget (₹)")}{pctField("commission_rate", "Aggregator commission rate", "Applies to the aggregator share only")}
            {pctField("aggregator_share", "Share of cash via aggregators", "Base ≈ ₹7L of ₹28.05L")}
          </div>
          <p className="text-[11.5px] text-stone mt-2">Conversion rates are held at full precision internally; presets use exact stage-count ratios, so the base case reproduces exactly ₹28.05L and the stretch case ₹47.25L.</p>
        </Card>
        <div className="col-span-3 space-y-4">
          {res && <>
            <div className="grid grid-cols-3 gap-3">
              <Kpi emphasis label="Expected gross cash collected" value={rupees(res.expected_gross_cash)} sub={lakh(res.expected_gross_cash)} info={res.formula} />
              <Kpi label="Expected signed value" value={rupees(res.expected_signed_value)} sub={`${num(Math.round(res.expected_signed_deals * 100) / 100)} signed deals`} />
              <Kpi label="Net cash after commission" value={rupees(res.net_cash_after_commission)} sub={`commission ${rupees(res.commission)} on ${lakh(res.aggregator_attributable_cash)}`} />
            </div>
            <Card title="Funnel & targets" subtitle={res.formula}>
              <div className="grid grid-cols-2 gap-5">
                <FunnelBars stages={stages.map((s) => ({ ...s, actual: Math.round(s.actual * 100) / 100 }))} />
                <dl className="text-[13px] space-y-1.5">
                  <div className="flex justify-between"><dt className="text-stone">Expected conversations</dt><dd className="num">{res.expected_conversations}</dd></div>
                  <div className="flex justify-between"><dt className="text-stone">Expected proposals</dt><dd className="num">{res.expected_proposals}</dd></div>
                  <div className="flex justify-between"><dt className="text-stone">Expected signed deals</dt><dd className="num">{res.expected_signed_deals}</dd></div>
                  <div className="flex justify-between"><dt className="text-stone">Net after commission & budget</dt><dd className="num">{rupees(res.net_cash_after_commission_and_budget)}</dd></div>
                  <div className="flex justify-between border-t border-line pt-1.5"><dt>Gap to base target ({lakh(res.base_target)})</dt><dd className="num font-semibold">{gap(res.gap_to_base)}</dd></div>
                  <div className="flex justify-between"><dt>Gap to stretch target ({lakh(res.stretch_target)})</dt><dd className="num font-semibold">{gap(res.gap_to_stretch)}</dd></div>
                </dl>
              </div>
            </Card>
          </>}
          <Card title="Saved scenarios" subtitle="Stored in the database; persists across refresh and restart">
            <div className="flex gap-2 mb-3"><Input placeholder="Scenario name" value={name} onChange={(e) => setName(e.target.value)} className="!w-[240px]" />
              <Button variant="primary" disabled={!name} onClick={async () => { try { await api.post("/api/planner/scenarios", { name, inputs }); setName(""); reload(); bump(); } catch (e: any) { setErr(e.message); } }}><Save size={13} />Save scenario</Button></div>
            {saved?.length ? <table><thead><tr><th>Name</th><th>Saved</th><th style={{ textAlign: "right" }}>Gross cash</th><th style={{ textAlign: "right" }}>Net after commission</th><th /></tr></thead><tbody>
              {saved.map((s) => <tr key={s.id} className="row"><td><b>{s.name}</b></td><td className="text-stone">{fmtDate(s.created_at)}</td><td className="text-right num">{rupees(s.results.expected_gross_cash)}</td><td className="text-right num">{rupees(s.results.net_cash_after_commission)}</td>
                <td className="text-right"><Button size="sm" onClick={() => load(s.inputs, s.name)}>Load</Button> <Button size="sm" variant="danger" aria-label="Delete scenario" onClick={async () => { await api.del(`/api/planner/scenarios/${s.id}`); reload(); }}><Trash2 size={12} /></Button></td></tr>)}</tbody></table> : <div className="text-stone text-[12.5px]">No saved scenarios yet.</div>}
          </Card>
        </div>
      </div>
      {mode === "active" && settings && <ForecastAssumptions settings={settings} onSave={updateSettings} />}
    </div>
  );
}

function ForecastAssumptions({ settings, onSave }: { settings: Row; onSave: (p: Row) => Promise<void> }) {
  const { data: cfg } = useData<Row>("/api/config");
  const [p, setP] = useState<Row>(settings.stage_probabilities); const [c, setC] = useState(String(settings.commission_default_rate * 100)); const [err, setErr] = useState<string | null>(null);
  if (!cfg) return null;
  return (
    <Card title="Forecast assumptions (active campaign)" subtitle="Proposed stage probabilities — planning assumptions, not historical rates. Changes recompute the live forecast.">
      {err && <Notice tone="terracotta">{err}</Notice>}
      <div className="grid grid-cols-7 gap-3">
        {cfg.pipeline_stages.filter((s: Row) => s.order >= 0 && s.key !== "signed").map((s: Row) => (
          <Field key={s.key} label={`${s.label} (%)`}><Input type="number" min={0} max={100} value={Math.round((p[s.key] ?? 0) * 100)} onChange={(e) => setP({ ...p, [s.key]: Math.min(1, Math.max(0, parseFloat(e.target.value || "0") / 100)) })} /></Field>))}
        <Field label="Default commission (%)"><Input type="number" step="0.5" min={0} max={50} value={c} onChange={(e) => setC(e.target.value)} /></Field>
      </div>
      <div className="mt-3 flex items-center gap-3"><Button variant="primary" onClick={async () => { try { await onSave({ stage_probabilities: p, commission_default_rate: parseFloat(c) / 100 }); setErr(null); } catch (e: any) { setErr(e.message); } }}>Apply assumptions</Button><Badge>Signed = 100%, Lost/Withdrawn = 0% (fixed)</Badge></div>
    </Card>
  );
}

import { useState } from "react";
import { Pause, Play, Pencil, Receipt, ListPlus, Scale } from "lucide-react";
import { useApp, useData } from "../hooks/useApp";
import { api, qs } from "../services/api";
import { Badge, Button, Card, ErrorBox, Loading, Notice, PageHeader, Progress, StatusBadge } from "../components/shared/ui";
import { DataTable } from "../components/shared/DataTable";
import { Modal } from "../components/shared/Modal";
import { Field, FormGrid, Input, Select, Textarea } from "../components/forms/Fields";
import TaskModal from "../components/forms/TaskModal";
import { SimpleBars, C } from "../components/charts/charts";
import { fmtDate, lakh, pct, rupees } from "../utils/format";
import { Row } from "../types";

const ALLOC: Record<string, [string, string]> = {
  double_down: ["Double down", "green"], double_down_after_validation: ["Double down after validating net cash", "green"], test_selectively: ["Test selectively", "amber"], deprioritize: ["Deprioritized — low-cost support", "grey"],
};

export default function Campaigns() {
  const { mode } = useApp();
  return mode === "active" ? <ActiveCampaigns /> : <HistoricalCampaigns />;
}

function ActiveCampaigns() {
  const { bump } = useApp();
  const { data, loading, error, reload } = useData<Row>("/api/active/campaigns");
  const [edit, setEdit] = useState<Row | null>(null);
  const [spend, setSpend] = useState<Row | null>(null);
  const [decide, setDecide] = useState<Row | null>(null);
  const [task, setTask] = useState<Row | null>(null);
  if (loading) return <Loading />;
  if (error || !data) return <ErrorBox error={error ?? "?"} onRetry={reload} />;
  const toggle = async (c: Row) => { await api.patch(`/api/active/campaigns/${c.id}`, { status: c.status === "paused" ? "active" : "paused" }); bump(); };
  return (
    <div className="space-y-4">
      <PageHeader title="Campaign management" subtitle="Five ranked strategic bets plus shared supporting outreach & contingency. Edits update every dashboard." />
      {data.warnings.map((w: string) => <Notice key={w} tone="terracotta">{w}</Notice>)}
      <div className="grid grid-cols-4 gap-3 text-[12.5px]">
        {[["Budget allocated", `${rupees(data.budget_total)} / ${rupees(data.budget_cap)}`, data.over_cap], ["Spent to date", rupees(data.spent_total), false], ["Contingency & supporting outreach", rupees(data.contingency), false], [`Cash targets (${data.case})`, `${lakh(data.cash_target_sum)} of ${lakh(data.cash_target_overall)}`, false]].map(([l, v, bad]) => (
          <div key={l as string} className={`bg-white border rounded-md px-3 py-2 ${bad ? "border-terracotta" : "border-line"}`}><div className="text-stone text-[11.5px]">{l}</div><div className="num font-semibold text-[15px]">{v}</div></div>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-4">
        {data.campaigns.map((c: Row) => {
          const inkind = c.type === "in_kind";
          const [aLabel, aTone] = ALLOC[c.allocation] ?? ["", "grey"];
          return (
            <Card key={c.id} className={c.status === "paused" ? "opacity-80" : ""}>
              <div className="flex items-start justify-between gap-2 pt-3">
                <div><div className="text-[11.5px] text-stone">{c.rank ? `RANK ${c.rank}` : "SUPPORT"} · {c.owner} · Days {c.start_day}–{c.end_day}</div><h3 className="text-[14.5px] font-semibold">{c.name}</h3></div>
                <div className="flex gap-1.5"><StatusBadge value={c.status} /><Badge tone={aTone}>{aLabel}</Badge></div>
              </div>
              <p className="text-[12.5px] text-stone mt-1">{c.objective}</p>
              <div className="grid grid-cols-3 gap-3 mt-3 text-[12.5px]">
                <div><div className="text-stone text-[11px]">{inkind ? "Cost-saving target" : "Cash target"} (base / stretch)</div><div className="num"><b className={data.case === "base" ? "" : "text-stone font-normal"}>{lakh(c.base_target)}</b> / <b className={data.case === "stretch" ? "" : "text-stone font-normal"}>{lakh(c.stretch_target)}</b></div></div>
                <div><div className="text-stone text-[11px]">{inkind ? "Committed (realized)" : "Cash collected"}</div><div className="num font-semibold">{inkind ? <>{lakh(c.committed_savings)} <span className="font-normal text-stone">({lakh(c.realized_savings)})</span></> : lakh(c.cash_collected)}</div></div>
                <div><div className="text-stone text-[11px]">Achievement</div><div className="num font-semibold">{pct(c.achievement, 0)}</div></div>
                <div><div className="text-stone text-[11px]">Budget used</div><div className="num">{rupees(c.spent)} / {rupees(c.budget)}</div><Progress value={c.budget_utilization} max={1} tone={c.budget_utilization > 1 ? "terracotta" : "forest"} /></div>
                <div><div className="text-stone text-[11px]">Qualified opps · signed</div><div className="num">{c.qualified_opportunities} · {c.signed_deals}</div></div>
                <div><div className="text-stone text-[11px]">{inkind ? "—" : "Signed value · net cash"}</div><div className="num">{inkind ? "not cash" : `${lakh(c.signed_value)} · ${lakh(c.net_cash)}`}</div></div>
              </div>
              <div className="mt-3 text-[12.5px] border-t border-[#ECEAE4] pt-2 space-y-1">
                <div><span className="text-stone">Primary KPI:</span> {c.primary_kpi}</div>
                <div className="flex items-center gap-2 flex-wrap"><span className="text-stone">Leading KPI:</span> {c.leading_kpi ? <><b>{c.leading_kpi.display}</b> <span className="text-stone">{c.leading_kpi.name}</span></> : "—"} {c.experiment_status && <StatusBadge value={c.experiment_status} label={c.recommendation} />}</div>
                <div className="text-stone">Risk: {c.risk}</div>
              </div>
              <div className="flex flex-wrap gap-1.5 mt-3">
                <Button size="sm" onClick={() => setEdit(c)}><Pencil size={12} />Edit</Button>
                <Button size="sm" onClick={() => setSpend(c)}><Receipt size={12} />Record spend</Button>
                <Button size="sm" onClick={() => toggle(c)}>{c.status === "paused" ? <><Play size={12} />Resume</> : <><Pause size={12} />Pause</>}</Button>
                <Button size="sm" onClick={() => setTask({ title: `${c.name}: `, campaign_id: c.id, owner_id: c.owner_id, priority: "medium" })}><ListPlus size={12} />Create task</Button>
                {c.experiment_status && <Button size="sm" onClick={() => setDecide(c)}><Scale size={12} />Log decision</Button>}
              </div>
            </Card>
          );
        })}
      </div>
      <div className="grid grid-cols-2 gap-4">
        <Card title="Decision log" subtitle="Scale / change / stop decisions with reasoning" pad={false}>
          <DataTable rows={data.decisions} empty="No decisions logged yet." cols={[
            { key: "d", header: "Date", render: (d) => fmtDate(d.decided_date) }, { key: "c", header: "Campaign", render: (d) => data.campaigns.find((c: Row) => c.id === d.campaign_id)?.name },
            { key: "x", header: "Decision", render: (d) => <StatusBadge value={d.decision} /> }, { key: "r", header: "Reasoning", render: (d) => <span className="text-[12.5px]">{d.reasoning}{d.observed_metric && <span className="text-stone"> · {d.observed_metric}</span>}</span> },
          ]} />
        </Card>
        <Card title="Prioritization framework" subtitle={data.prioritization.note}>
          <div className="space-y-1.5 text-[12.5px]">{data.prioritization.criteria.map((c: Row) => <div key={c.key} className="flex items-center gap-2"><div className="w-[150px]">{c.label}</div><div className="flex-1"><Progress value={c.weight} max={0.5} /></div><b className="num w-10 text-right">{Math.round(c.weight * 100)}%</b></div>)}</div>
          <p className="text-[12px] text-stone mt-3">Strategic allocation — <b>Double down:</b> alumni & faculty; aggregators once net cash is validated. <b>Test selectively:</b> in-kind, talent-led, inbound. <b>Deprioritize:</b> cold email, standalone LinkedIn, dormant revival (historically 33 opportunities, 0 confirmed) — kept as low-cost support.</p>
        </Card>
      </div>
      {edit && <EditCampaign c={edit} all={data.campaigns} cap={data.budget_cap} onClose={() => setEdit(null)} />}
      {spend && <SpendModal c={spend} onClose={() => setSpend(null)} />}
      {decide && <DecisionModal c={decide} onClose={() => setDecide(null)} />}
      {task && <TaskModal initial={task} onClose={() => setTask(null)} />}
    </div>
  );
}

function EditCampaign({ c, all, cap, onClose }: { c: Row; all: Row[]; cap: number; onClose: () => void }) {
  const { team, bump } = useApp();
  const [f, setF] = useState<Row>({ ...c }); const [err, setErr] = useState<string | null>(null);
  const otherBudget = all.filter((x) => x.id !== c.id).reduce((a, x) => a + (x.budget || 0), 0);
  const total = otherBudget + Number(f.budget || 0);
  const save = async () => {
    try { await api.patch(`/api/active/campaigns/${c.id}`, { name: f.name, owner_id: f.owner_id, status: f.status, base_target: Number(f.base_target), stretch_target: Number(f.stretch_target), budget: Number(f.budget), start_day: Number(f.start_day), end_day: Number(f.end_day) }); bump(); onClose(); } catch (e: any) { setErr(e.message); }
  };
  return (
    <Modal title={`Edit campaign — ${c.name}`} onClose={onClose} footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" onClick={save}>Save</Button></>}>
      <div className="space-y-3">{err && <Notice tone="terracotta">{err}</Notice>}
        {total > cap && <Notice tone="terracotta">Total allocated budget would be {rupees(total)}, above the {rupees(cap)} direct campaign budget.</Notice>}
        <FormGrid>
          <Field label="Name"><Input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
          <Field label="Owner"><Select value={f.owner_id ?? ""} onChange={(v) => setF({ ...f, owner_id: v })} options={team.map((t) => ({ value: t.id, label: t.name }))} /></Field>
          <Field label="Status"><Select value={f.status} onChange={(v) => setF({ ...f, status: v })} options={[{ value: "active", label: "Active" }, { value: "paused", label: "Paused" }, { value: "completed", label: "Completed" }]} /></Field>
          <Field label="Budget (₹)"><Input type="number" min={0} value={f.budget} onChange={(e) => setF({ ...f, budget: e.target.value })} /></Field>
          <Field label={`Base target (₹${c.type === "in_kind" ? ", cost saved" : ", cash"})`}><Input type="number" min={0} value={f.base_target} onChange={(e) => setF({ ...f, base_target: e.target.value })} /></Field>
          <Field label="Stretch target (₹)"><Input type="number" min={0} value={f.stretch_target} onChange={(e) => setF({ ...f, stretch_target: e.target.value })} /></Field>
          <Field label="Start day"><Input type="number" min={1} max={90} value={f.start_day} onChange={(e) => setF({ ...f, start_day: e.target.value })} /></Field>
          <Field label="End day"><Input type="number" min={1} max={90} value={f.end_day} onChange={(e) => setF({ ...f, end_day: e.target.value })} /></Field>
        </FormGrid>
        <p className="text-[11.5px] text-stone">Edits apply to this campaign record only. data/config/strategy.json is not changed and will not overwrite your edits.</p>
      </div>
    </Modal>
  );
}
function SpendModal({ c, onClose }: { c: Row; onClose: () => void }) {
  const { bump } = useApp(); const [f, setF] = useState<Row>({ amount: "", date: "", description: "" }); const [err, setErr] = useState<string | null>(null);
  return (
    <Modal title={`Record expenditure — ${c.name}`} onClose={onClose} footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!f.amount} onClick={async () => { try { await api.post("/api/active/expenditures", { campaign_id: c.id, amount: Number(f.amount), date: f.date || null, description: f.description }); bump(); onClose(); } catch (e: any) { setErr(e.message); } }}>Record</Button></>}>
      <div className="space-y-3">{err && <Notice tone="terracotta">{err}</Notice>}<div className="text-[12.5px] text-stone">Spent {rupees(c.spent)} of {rupees(c.budget)}.</div>
        <FormGrid><Field label="Amount (₹)"><Input type="number" min={1} value={f.amount} onChange={(e) => setF({ ...f, amount: e.target.value })} autoFocus /></Field><Field label="Date" hint="Defaults to as-of date"><Input type="date" value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} /></Field></FormGrid>
        <Field label="Description"><Input value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field></div>
    </Modal>
  );
}
export function DecisionModal({ c, onClose, observed }: { c: Row; onClose: () => void; observed?: string }) {
  const { bump } = useApp(); const { data: ex } = useData<Row>("/api/active/experiments");
  const e = ex?.experiments.find((x: Row) => x.campaign_id === (c.campaign_id ?? c.id));
  const [f, setF] = useState<Row>({ decision: "continue", reasoning: "", observed_metric: observed ?? "" }); const [err, setErr] = useState<string | null>(null);
  return (
    <Modal title={`Log decision — ${c.name ?? c.campaign_name}`} onClose={onClose} footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={f.reasoning.length < 3} onClick={async () => { try { await api.post("/api/active/decisions", { campaign_id: c.campaign_id ?? c.id, experiment_id: e?.id ?? null, decision: f.decision, reasoning: f.reasoning, observed_metric: f.observed_metric || (e ? `${e.metric_name}: ${e.value_display}` : null) }); bump(); onClose(); } catch (x: any) { setErr(x.message); } }}>Save decision</Button></>}>
      <div className="space-y-3">{err && <Notice tone="terracotta">{err}</Notice>}
        {e && <Notice tone="grey">Engine recommendation: <b>{e.recommendation}</b> — {e.metric_name}: {e.value_display}. You can override it; your reasoning is logged.</Notice>}
        <Field label="Decision"><Select value={f.decision} onChange={(v) => setF({ ...f, decision: v })} options={[{ value: "scale", label: "Scale" }, { value: "change", label: "Change" }, { value: "stop", label: "Stop" }, { value: "continue", label: "Continue pilot (insufficient evidence)" }]} /></Field>
        <Field label="Reasoning"><Textarea value={f.reasoning} onChange={(ev) => setF({ ...f, reasoning: ev.target.value })} placeholder="What evidence supports this decision?" /></Field>
      </div>
    </Modal>
  );
}

function HistoricalCampaigns() {
  const { hCutoff } = useApp();
  const { data, loading, error, reload } = useData<Row>("/api/historical/campaigns" + qs({ cutoff: hCutoff }));
  if (loading) return <Loading />; if (error || !data) return <ErrorBox error={error ?? "?"} onRetry={reload} />;
  const bars = data.campaigns.map((c: Row) => ({ name: c.name.replace("Sponsor", "").split(" ").slice(0, 2).join(" "), value: c.confirmed_cash_value_inr, zero: c.confirmed_all === 0 }));
  return (
    <div className="space-y-4">
      <PageHeader title="Historical acquisition campaigns — CampusFest 2025" subtitle="SC01–SC06 as recorded in the workbook. Campaign association is observational, not causal." />
      <Notice tone={data.deprioritized_check.verified ? "green" : "amber"}>Slide 2 claim verified from the workbook: Brand Discovery Email + Brand Leader LinkedIn + Past Conversation Revival generated <b>{data.deprioritized_check.opportunities} opportunities and {data.deprioritized_check.confirmed} confirmed partnerships</b>.</Notice>
      <Card title="Confirmed cash-type value by originating campaign" subtitle="Reported value, not cash received. In-kind confirmations are excluded here.">
        <SimpleBars data={bars} dataKey="value" nameKey="name" fmt={(v) => lakh(v)} highlight={(r) => (r.zero ? C.terracotta : C.forest)} />
      </Card>
      <Card pad={false} title="Campaign detail"><DataTable rows={data.campaigns.map((c: Row) => ({ ...c, id: c.campaign_id }))} cols={[
        { key: "n", header: "Campaign", render: (c) => <div><b>{c.name}</b><div className="text-[11.5px] text-stone">{c.campaign_id} · {c.channel} · {c.owner}</div></div> },
        { key: "o", header: "Opportunities", align: "right", render: (c) => c.opportunities }, { key: "ca", header: "Confirmed (all support)", align: "right", render: (c) => c.confirmed_all },
        { key: "cc", header: "Confirmed cash", align: "right", render: (c) => c.confirmed_cash }, { key: "v", header: "Cash-type value", align: "right", render: (c) => rupees(c.confirmed_cash_value_inr) },
        { key: "iv", header: "In-kind value", align: "right", render: (c) => rupees(c.confirmed_inkind_value_inr) }, { key: "t", header: "Touches", align: "right", render: (c) => c.touches }, { key: "m", header: "Meetings held", align: "right", render: (c) => c.meetings_held },
      ]} /></Card>
    </div>
  );
}

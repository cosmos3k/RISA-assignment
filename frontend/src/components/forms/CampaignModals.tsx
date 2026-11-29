import { useState } from "react";
import { useApp, useData } from "../../hooks/useApp";
import { api } from "../../services/api";
import { Button, Notice } from "../shared/ui";
import { Modal } from "../shared/Modal";
import { Field, FormGrid, Input, Select, Textarea } from "./Fields";
import { rupees } from "../../utils/format";
import { Row } from "../../types";

export function EditCampaign({ c, all, cap, onClose }: { c: Row; all: Row[]; cap: number; onClose: () => void }) {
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
export function SpendModal({ c, onClose }: { c: Row; onClose: () => void }) {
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


import { useEffect, useState } from "react";
import { api } from "../../services/api";
import { useApp } from "../../hooks/useApp";
import { Modal } from "../shared/Modal";
import { Button, Notice } from "../shared/ui";
import { Field, FormGrid, Input, Select, Textarea } from "./Fields";
import { Row } from "../../types";

/** Used for both manual task creation and the insight -> task workflow (prefilled; saved only on confirmation). */
export default function TaskModal({ initial, insightKey, onClose, onSaved }: { initial: Row; insightKey?: string | null; onClose: () => void; onSaved?: (id: string) => void }) {
  const { team, campaigns, bump } = useApp();
  const editing = !!initial.id;
  const [f, setF] = useState<Row>({ priority: "medium", status: "todo", ...initial });
  const [opps, setOpps] = useState<Row[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("/api/active/opportunities").then(setOpps).catch(() => {}); }, []);
  const set = (k: string) => (v: any) => setF((p) => ({ ...p, [k]: v === "" ? null : v }));

  const save = async () => {
    setBusy(true); setErr(null);
    try {
      const body = { title: f.title, description: f.description, owner_id: f.owner_id, campaign_id: f.campaign_id, opportunity_id: f.opportunity_id, sponsor_id: f.sponsor_id, priority: f.priority, due_date: f.due_date, status: f.status };
      const r = editing ? await api.patch(`/api/active/tasks/${initial.id}`, body) : await api.post("/api/active/tasks", { ...body, insight_key: insightKey ?? f.insight_key ?? null });
      bump(); onSaved?.(r.id ?? initial.id); onClose();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };
  return (
    <Modal title={editing ? `Edit task ${initial.id}` : insightKey ? "Create task from insight" : "New task"} onClose={onClose}
      footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={busy || !f.title} onClick={save}>{editing ? "Save changes" : "Confirm & create task"}</Button></>}>
      <div className="space-y-3">
        {insightKey && !editing && <Notice tone="grey">Prefilled from a recommendation. Review and edit, then confirm — nothing is saved until you do.</Notice>}
        {err && <Notice tone="terracotta">{err}</Notice>}
        <Field label="Task title"><Input value={f.title ?? ""} onChange={(e) => set("title")(e.target.value)} autoFocus /></Field>
        <Field label="Description"><Textarea value={f.description ?? ""} onChange={(e) => set("description")(e.target.value)} rows={4} /></Field>
        <FormGrid>
          <Field label="Campaign"><Select value={f.campaign_id ?? ""} onChange={set("campaign_id")} placeholder="— none —" options={campaigns.map((c) => ({ value: c.id, label: c.name }))} /></Field>
          <Field label="Related opportunity"><Select value={f.opportunity_id ?? ""} onChange={(v) => { set("opportunity_id")(v); const o = opps.find((x) => x.id === v); if (o) setF((p) => ({ ...p, opportunity_id: v, sponsor_id: o.sponsor_id })); }} placeholder="— none —" options={opps.map((o) => ({ value: o.id, label: `${o.id} · ${o.sponsor}` }))} /></Field>
          <Field label="Owner"><Select value={f.owner_id ?? ""} onChange={set("owner_id")} placeholder="— unassigned —" options={team.map((t) => ({ value: t.id, label: `${t.name} (${t.role})` }))} /></Field>
          <Field label="Due date"><Input type="date" value={f.due_date ?? ""} onChange={(e) => set("due_date")(e.target.value)} /></Field>
          <Field label="Priority"><Select value={f.priority} onChange={set("priority")} options={[{ value: "high", label: "High" }, { value: "medium", label: "Medium" }, { value: "low", label: "Low" }]} /></Field>
          {editing && <Field label="Status"><Select value={f.status} onChange={set("status")} options={[{ value: "todo", label: "To do" }, { value: "in_progress", label: "In progress" }, { value: "blocked", label: "Blocked" }, { value: "completed", label: "Completed" }]} /></Field>}
        </FormGrid>
        {editing && f.completed_date && <div className="text-[12px] text-stone">Completed on {f.completed_date}. Completing a task never changes revenue figures.</div>}
      </div>
    </Modal>
  );
}

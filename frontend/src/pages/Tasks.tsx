import { useState } from "react";
import { Plus } from "lucide-react";
import { useApp, useData } from "../hooks/useApp";
import { api, qs } from "../services/api";
import { Badge, Button, Card, ErrorBox, Loading, PageHeader, StatusBadge } from "../components/shared/ui";
import ActiveOnly from "../components/shared/ActiveOnly";
import { Kpi } from "../components/dashboard/Kpi";
import { DataTable } from "../components/shared/DataTable";
import { Input, Select } from "../components/forms/Fields";
import TaskModal from "../components/forms/TaskModal";
import { fmtDate, pct } from "../utils/format";
import { TASK_STATUS, Row } from "../types";

export default function Tasks() {
  const { mode } = useApp();
  if (mode !== "active") return <ActiveOnly title="Tasks" />;
  return <Active />;
}

function Active() {
  const { team, campaigns, bump } = useApp();
  const [f, setF] = useState({ search: "", status: "", owner_id: "", campaign_id: "", priority: "" });
  const [edit, setEdit] = useState<Row | "new" | null>(null);
  const { data, loading, error, reload } = useData<Row>("/api/active/tasks" + qs(f));
  const setStatus = async (t: Row, status: string) => { await api.patch(`/api/active/tasks/${t.id}`, { status }); bump(); };
  if (loading) return <Loading />; if (error || !data) return <ErrorBox error={error ?? "?"} onRetry={reload} />;
  const st = data.stats;
  return (
    <div className="space-y-4">
      <PageHeader title="Task management" subtitle="Execution layer: owners, deadlines, action items. Completing a task never changes revenue — that comes only from financial records." actions={<Button variant="primary" onClick={() => setEdit("new")}><Plus size={14} />New task</Button>} />
      <div className="grid grid-cols-5 gap-3">
        <Kpi label="Completion rate" value={pct(st.completion_rate, 0)} sub={`${st.completed} of ${st.total}`} /><Kpi label="Overdue" value={st.overdue} tone={st.overdue ? "bad" : undefined} /><Kpi label="Due today" value={st.due_today} />
        <Kpi label="Upcoming" value={st.upcoming} /><Kpi label="Blocked" value={st.blocked} tone={st.blocked ? "warn" : undefined} />
      </div>
      <Card pad={false}>
        <div className="p-3 flex flex-wrap gap-2 border-b border-line">
          <Input placeholder="Search tasks…" value={f.search} onChange={(e) => setF({ ...f, search: e.target.value })} className="!w-[240px]" />
          <Select value={f.status} onChange={(v) => setF({ ...f, status: v })} placeholder="All statuses" options={TASK_STATUS.map((s) => ({ value: s.key, label: s.label }))} className="!w-[150px]" />
          <Select value={f.owner_id} onChange={(v) => setF({ ...f, owner_id: v })} placeholder="All owners" options={team.map((t) => ({ value: t.id, label: t.name }))} className="!w-[160px]" />
          <Select value={f.campaign_id} onChange={(v) => setF({ ...f, campaign_id: v })} placeholder="All campaigns" options={campaigns.map((c) => ({ value: c.id, label: c.name }))} className="!w-[230px]" />
          <Select value={f.priority} onChange={(v) => setF({ ...f, priority: v })} placeholder="Any priority" options={["high", "medium", "low"].map((p) => ({ value: p, label: p }))} className="!w-[130px]" />
        </div>
        <DataTable rows={data.tasks} onRowClick={setEdit} maxHeight="calc(100vh - 380px)" cols={[
          { key: "c", header: "", width: "28px", render: (t) => <input type="checkbox" aria-label={`Mark ${t.id} complete`} checked={t.status === "completed"} onClick={(e) => e.stopPropagation()} onChange={(e) => setStatus(t, e.target.checked ? "completed" : "todo")} /> },
          { key: "t", header: "Task", render: (t) => <div className={t.status === "completed" ? "line-through text-stone" : ""}><b>{t.title}</b><div className="text-[11.5px] text-stone">{t.id}{t.insight_key && " · from insight"}{t.sponsor && ` · ${t.sponsor}`}{t.opportunity_id && ` · ${t.opportunity_id}`}</div></div> },
          { key: "o", header: "Owner", render: (t) => t.owner ?? "—" }, { key: "cm", header: "Campaign", render: (t) => <span className="text-[12.5px]">{t.campaign ?? "—"}</span> },
          { key: "p", header: "Priority", render: (t) => <StatusBadge value={t.priority} /> },
          { key: "d", header: "Due", render: (t) => <span className={t.overdue ? "text-terracotta font-medium" : ""}>{fmtDate(t.due_date)}{t.overdue ? " · overdue" : t.due_today ? " · today" : ""}</span> },
          { key: "s", header: "Status", render: (t) => <select aria-label="Status" value={t.status} onClick={(e) => e.stopPropagation()} onChange={(e) => setStatus(t, e.target.value)} className="border border-line rounded px-1.5 py-1 text-[12.5px] bg-white">{TASK_STATUS.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}</select> },
          { key: "cd", header: "Created / completed", render: (t) => <span className="text-[12px] text-stone">{fmtDate(t.created_date)}{t.completed_date && ` → ${fmtDate(t.completed_date)}`}</span> },
        ]} />
      </Card>
      {edit && <TaskModal initial={edit === "new" ? {} : edit} onClose={() => setEdit(null)} />}
    </div>
  );
}

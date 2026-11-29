import { useState } from "react";
import { Plus } from "lucide-react";
import { useApp, useData } from "../hooks/useApp";
import { api } from "../services/api";
import { Button, Card, ErrorBox, Loading, PageHeader, StatusBadge, Tabs } from "../components/shared/ui";
import { Kpi } from "../components/dashboard/Kpi";
import { DataTable } from "../components/shared/DataTable";
import InsightList from "../components/dashboard/InsightList";
import TaskModal from "../components/forms/TaskModal";
import { fmtDate, pct } from "../utils/format";
import { TASK_STATUS, Row } from "../types";

export default function Actions() {
  const { team, bump } = useApp();
  const { data: ins, loading: li, error: ei, reload: ri } = useData<Row>("/api/active/insights");
  const { data, loading, error, reload } = useData<Row>("/api/active/tasks");
  const [recFilter, setRecFilter] = useState("high");
  const [view, setView] = useState("attention");
  const [edit, setEdit] = useState<Row | "new" | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const patch = async (t: Row, body: Row) => { setErr(null); try { await api.patch(`/api/active/tasks/${t.id}`, body); bump(); } catch (e: any) { setErr(e.message); } };
  const insights: Row[] = ins?.insights ?? [];
  const high = insights.filter((i) => i.severity === "high");
  const shownRecs = recFilter === "high" ? high : recFilter === "open" ? insights.filter((i) => !i.task_exists) : insights;
  const tasks: Row[] = data?.tasks ?? [];
  const tView = tasks.filter((t) => view === "all" || (view === "attention" && t.status !== "completed") || (view === "overdue" && t.overdue) || (view === "upcoming" && (t.upcoming || t.due_today)) || (view === "completed" && t.status === "completed"));
  const st = data?.stats;
  return (
    <div className="space-y-4 max-w-[1280px]">
      <PageHeader title="What should the team do next?" subtitle="Recommendations come from fixed business rules applied to live data (not AI). Turn any recommendation into a task — nothing is created until you confirm."
        actions={<Button variant="primary" onClick={() => setEdit("new")}><Plus size={14} />New task</Button>} />
      <div className="grid grid-cols-4 gap-3">
        <Kpi label="High-priority recommendations" value={high.length} tone={high.length ? "bad" : "good"} sub={`${insights.length} recommendations in total`} />
        <Kpi label="Overdue tasks" value={st?.overdue ?? "—"} tone={st?.overdue ? "bad" : undefined} sub={st ? `${st.blocked} blocked` : ""} />
        <Kpi label="Due today or upcoming" value={st ? st.due_today + st.upcoming : "—"} sub={st ? `${st.due_today} due today` : ""} />
        <Kpi label="Tasks completed" value={pct(st?.completion_rate ?? null, 0)} sub={st ? `${st.completed} of ${st.total}` : ""} />
      </div>

      <Card title="Recommendations" subtitle="Each shows what we see, the rule it breaks, and a suggested action"
        actions={<Tabs value={recFilter} onChange={setRecFilter} tabs={[{ key: "high", label: `High priority (${high.length})` }, { key: "open", label: "Without a task" }, { key: "all", label: `All (${insights.length})` }]} />}>
        {li ? <Loading /> : ei ? <ErrorBox error={ei} onRetry={ri} /> : <div className="max-h-[460px] overflow-y-auto pr-1"><InsightList insights={shownRecs} compact /></div>}
      </Card>

      <Card pad={false} title="Tasks" subtitle="Owners, deadlines and status. Completing a task never changes revenue — revenue only changes through recorded payments."
        actions={<Tabs value={view} onChange={setView} tabs={[{ key: "attention", label: "Needs attention" }, { key: "overdue", label: `Overdue${st ? ` (${st.overdue})` : ""}` }, { key: "upcoming", label: "Upcoming" }, { key: "completed", label: "Completed" }, { key: "all", label: "All" }]} />}>
        {err && <div className="px-4 text-terracotta text-[12.5px]">{err}</div>}
        {loading ? <Loading /> : error ? <div className="p-3"><ErrorBox error={error} onRetry={reload} /></div> : (
          <DataTable rows={tView} onRowClick={setEdit} empty="No tasks in this view." cols={[
            { key: "c", header: "", width: "28px", render: (t) => <input type="checkbox" aria-label={`Mark ${t.title} complete`} checked={t.status === "completed"} onClick={(e) => e.stopPropagation()} onChange={(e) => patch(t, { status: e.target.checked ? "completed" : "todo" })} /> },
            { key: "t", header: "Task", render: (t) => <div className={t.status === "completed" ? "line-through text-stone" : ""}><b>{t.title}</b><div className="text-[11.5px] text-stone">{t.campaign ?? t.sponsor ?? "General"}{t.insight_key && " · from a recommendation"}</div></div> },
            { key: "o", header: "Owner", render: (t) => <select aria-label="Owner" value={t.owner_id ?? ""} onClick={(e) => e.stopPropagation()} onChange={(e) => patch(t, { owner_id: e.target.value || null })} className="border border-line rounded px-1.5 py-1 text-[12.5px] bg-white max-w-[150px]"><option value="">Unassigned</option>{team.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</select> },
            { key: "p", header: "Priority", render: (t) => <select aria-label="Priority" value={t.priority} onClick={(e) => e.stopPropagation()} onChange={(e) => patch(t, { priority: e.target.value })} className="border border-line rounded px-1.5 py-1 text-[12.5px] bg-white">{["high", "medium", "low"].map((p) => <option key={p} value={p}>{p}</option>)}</select> },
            { key: "d", header: "Deadline", render: (t) => <span className={t.overdue ? "text-terracotta font-medium" : ""}>{fmtDate(t.due_date)}{t.overdue ? " · overdue" : t.due_today ? " · today" : ""}</span> },
            { key: "s", header: "Status", render: (t) => <select aria-label="Status" value={t.status} onClick={(e) => e.stopPropagation()} onChange={(e) => patch(t, { status: e.target.value })} className="border border-line rounded px-1.5 py-1 text-[12.5px] bg-white">{TASK_STATUS.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}</select> },
            { key: "x", header: "", render: (t) => t.completed_date ? <span className="text-[11.5px] text-stone">done {fmtDate(t.completed_date)}</span> : <StatusBadge value={t.priority} /> },
          ]} />
        )}
      </Card>
      {edit && <TaskModal initial={edit === "new" ? {} : edit} onClose={() => setEdit(null)} />}
    </div>
  );
}

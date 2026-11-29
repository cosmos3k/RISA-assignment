import { useState } from "react";
import { ArrowRight, ListPlus, Scale } from "lucide-react";
import { useApp, useData } from "../hooks/useApp";
import { Badge, Button, Card, ErrorBox, Loading, Notice, PageHeader, StatusBadge } from "../components/shared/ui";
import ActiveOnly from "../components/shared/ActiveOnly";
import InsightList from "../components/dashboard/InsightList";
import TaskModal from "../components/forms/TaskModal";
import { DecisionModal } from "./Campaigns";
import { Row } from "../types";
import { fmtDate } from "../utils/format";

const TONE: Record<string, string> = { scale: "border-forest", change: "border-amber", stop: "border-terracotta", insufficient_evidence: "border-amber", collecting_data: "border-line", not_started: "border-line", completed: "border-ink" };

export default function Experiments() {
  const { mode } = useApp();
  if (mode !== "active") return <ActiveOnly title="Experiments & Insights" />;
  return <Active />;
}

function Active() {
  const { data, loading, error, reload } = useData<Row>("/api/active/experiments");
  const { data: ins } = useData<Row>("/api/active/insights");
  const [tab, setTab] = useState<"exp" | "ins">("exp");
  const [task, setTask] = useState<{ t: Row; key: string } | null>(null);
  const [decide, setDecide] = useState<Row | null>(null);
  const [kind, setKind] = useState("");
  if (loading) return <Loading />; if (error || !data) return <ErrorBox error={error ?? "?"} onRetry={reload} />;
  const insights: Row[] = ins?.insights ?? [];
  const forExp = (e: Row) => insights.find((i) => i.kind === "experiment" && i.key.startsWith(`exp:${e.id}:`));
  const kinds = [...new Set(insights.map((i) => i.kind))];
  return (
    <div className="space-y-4">
      <PageHeader title="Experiments & insights" subtitle={<>Day {data.campaign_day} · <b>Performance Insights</b> — deterministic rules from the Slide-3 framework, calculated from live records (not AI).</>} />
      <div className="flex items-center gap-2 text-[12.5px] text-stone flex-wrap">
        {data.workflow.map((w: string, i: number) => <span key={w} className="flex items-center gap-2"><Badge tone={w === "Recommend" ? "green" : "grey"}>{i + 1} {w}</Badge>{i < 4 && <ArrowRight size={12} />}</span>)}
        <span className="ml-3">Cadence — daily: {data.cadence.daily} · weekly: {data.cadence.weekly} · fortnightly: {data.cadence.fortnightly}</span>
      </div>
      <div className="inline-flex border border-line rounded-md overflow-hidden text-[13px]">
        <button className={`px-3 py-1.5 ${tab === "exp" ? "bg-forest text-white" : "bg-white"}`} onClick={() => setTab("exp")}>Experiments ({data.experiments.length})</button>
        <button className={`px-3 py-1.5 ${tab === "ins" ? "bg-forest text-white" : "bg-white"}`} onClick={() => setTab("ins")}>All insights & guardrails ({insights.length})</button>
      </div>
      {tab === "exp" ? (
        <div className="space-y-4">
          <Notice tone="grey">{data.sample_note} Thresholds apply only after the pilot window and enough observations; with insufficient data the pilot continues rather than stops.</Notice>
          {data.experiments.map((e: Row) => {
            const i = forExp(e);
            return (
              <Card key={e.id} className={`border-l-4 ${TONE[e.status]}`}>
                <div className="pt-3 flex items-start justify-between gap-3">
                  <div><div className="text-[11.5px] text-stone">RANK {e.rank} · {e.id} · owner {e.owner}</div><h3 className="text-[15px] font-semibold">{e.campaign_name}</h3><p className="text-[12.5px] text-stone mt-0.5">Hypothesis: {e.hypothesis}</p></div>
                  <div className="text-right shrink-0"><StatusBadge value={e.status} label={e.recommendation} />{e.needs_decision && <div className="text-[11.5px] text-[#8a6420] mt-1">Decision due</div>}</div>
                </div>
                <div className="grid grid-cols-4 gap-4 mt-3 text-[12.5px]">
                  <div><div className="text-stone text-[11px]">Leading KPI</div><div>{e.metric_name}</div></div>
                  <div><div className="text-stone text-[11px]">Current measured value</div><div className="text-[20px] font-semibold num">{e.value_display}</div><div className="text-stone">sample {e.sample_size} · {e.partners.length ? `${e.matured_sample} partners evaluated` : `${e.matured_sample} matured`} (min {e.min_sample ?? "—"})</div></div>
                  <div><div className="text-stone text-[11px]">Thresholds</div><div className="space-y-0.5"><div><Badge tone="green">Scale</Badge> {e.thresholds.scale}</div><div><Badge tone="amber">Change</Badge> {e.thresholds.change}</div><div><Badge tone="terracotta">Stop</Badge> {e.thresholds.stop}</div></div></div>
                  <div><div className="text-stone text-[11px]">Pilot</div><div>{e.pilot_scope}</div><div className="text-stone">Start {fmtDate(e.start_date)} · review {fmtDate(e.review_date)}</div></div>
                </div>
                <div className="mt-3 text-[12.5px] space-y-1.5 border-t border-[#ECEAE4] pt-2">
                  {e.explanation.map((x: string, n: number) => <div key={n}>• {x}</div>)}
                  {e.secondary && <div className="text-stone">{e.secondary.name}: {e.secondary.display ?? ""} {e.secondary.detail}</div>}
                  {e.breakdown?.length > 0 && <div><b>Segments:</b> {e.breakdown.map((b: Row) => `${b.segment} ${b.rate_display} (${b.meetings}/${b.qualified_matured})`).join(" · ")}</div>}
                  {e.guardrails?.length > 0 && <div className="flex flex-wrap gap-2">{e.guardrails.map((g: Row) => <Badge key={g.name} tone={g.ok ? "green" : "terracotta"} title={g.detail}>{g.ok ? "✓" : "✗"} {g.name}</Badge>)}</div>}
                  <div><b>Corrective action:</b> {e.action}</div>
                  {e.validate?.length > 0 && <div className="text-stone">Validate before scaling: {e.validate.join(", ")}</div>}
                  {e.last_decision && <div className="text-stone">Last logged decision: <b>{e.last_decision.decision}</b> on {fmtDate(e.last_decision.decided_date)} — {e.last_decision.reasoning}</div>}
                </div>
                {e.partners.length > 0 && (
                  <table className="mt-3"><thead><tr><th>Partner</th><th>Window</th><th style={{ textAlign: "right" }}>Qualified</th><th>Status</th><th>Detail</th></tr></thead><tbody>
                    {e.partners.map((p: Row) => <tr key={p.partner_id} className="row"><td><b>{p.partner}</b></td><td>{fmtDate(p.onboarded)} → {fmtDate(p.window_end)}</td><td className="text-right num">{p.qualified}</td><td><StatusBadge value={p.status} />{p.blocked && <Badge tone="amber"> blocked</Badge>}</td><td className="text-[12px] text-stone">{p.note}</td></tr>)}
                  </tbody></table>
                )}
                {e.evidence.length > 0 && !e.partners.length && <details className="mt-2 text-[12px] text-stone"><summary className="cursor-pointer">Supporting records ({e.evidence.length})</summary><div className="mt-1">{e.evidence.map((r: Row) => r.label).join(" · ")}</div></details>}
                <div className="flex gap-2 mt-3 pb-1">
                  {i ? (i.task_exists ? <Badge tone="green">Task {i.existing_task_id} open</Badge> : <Button size="sm" variant="primary" onClick={() => setTask({ t: i.task, key: i.key })}><ListPlus size={13} />Create task</Button>) : <span className="text-[12px] text-stone self-center">No decision triggered yet.</span>}
                  <Button size="sm" onClick={() => setDecide({ campaign_id: e.campaign_id, campaign_name: e.campaign_name })}><Scale size={13} />Log decision</Button>
                </div>
              </Card>
            );
          })}
        </div>
      ) : (
        <Card title="All insights" subtitle="Experiment decisions, partner-level calls and campaign-wide guardrails (pipeline health, deal velocity, payment realization, budget, in-kind deadlines, commission, next actions).">
          <div className="flex gap-1.5 mb-2 flex-wrap"><button onClick={() => setKind("")} className={`px-2 py-0.5 rounded border text-[12px] ${!kind ? "bg-forest text-white border-forest" : "border-line bg-white"}`}>All</button>{kinds.map((k) => <button key={k} onClick={() => setKind(k)} className={`px-2 py-0.5 rounded border text-[12px] ${kind === k ? "bg-forest text-white border-forest" : "border-line bg-white"}`}>{k}</button>)}</div>
          <InsightList insights={insights.filter((i) => !kind || i.kind === kind)} />
        </Card>
      )}
      {task && <TaskModal initial={task.t} insightKey={task.key} onClose={() => setTask(null)} />}
      {decide && <DecisionModal c={decide} onClose={() => setDecide(null)} />}
    </div>
  );
}

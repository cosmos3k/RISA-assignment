import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ChevronDown, ChevronRight, ListPlus, Pause, Pencil, Play, Receipt, Scale } from "lucide-react";
import { useApp, useData } from "../hooks/useApp";
import { api, qs } from "../services/api";
import { Badge, Button, Card, DecisionBadge, Disclosure, ErrorBox, Loading, Notice, PageHeader, Progress, StatusBadge } from "../components/shared/ui";
import { DataTable } from "../components/shared/DataTable";
import TaskModal from "../components/forms/TaskModal";
import { DecisionModal, EditCampaign, SpendModal } from "../components/forms/CampaignModals";
import { fmtDate, lakh, pct, rupees, titleCase } from "../utils/format";
import { STAGES, Row } from "../types";

const ALLOC: Record<string, string> = { double_down: "Double down", double_down_after_validation: "Double down once net cash is proven", test_selectively: "Test selectively", deprioritize: "Deprioritized" };

export default function Strategies() {
  const { data, loading, error, reload } = useData<Row>("/api/active/campaigns");
  const { data: ex } = useData<Row>("/api/active/experiments");
  const { data: ins } = useData<Row>("/api/active/insights");
  const [sp, setSp] = useSearchParams();
  const [open, setOpen] = useState<string | null>(sp.get("open"));
  useEffect(() => { if (sp.get("open")) { setOpen(sp.get("open")); setSp({}, { replace: true }); } }, [sp]);
  if (loading) return <Loading label="Loading growth strategies…" />;
  if (error || !data) return <ErrorBox error={error ?? "No data"} onRetry={reload} />;
  const exps: Row[] = ex?.experiments ?? [];
  const insights: Row[] = ins?.insights ?? [];
  const ranked = data.campaigns.filter((c: Row) => c.rank);
  const support = data.campaigns.find((c: Row) => !c.rank);
  return (
    <div className="space-y-4 max-w-[1280px]">
      <PageHeader title="Which growth strategies are working?" subtitle={<>The five ranked bets from the strategy presentation. Each is run as a small test with clear <b>scale / change / stop</b> rules.</>} />
      {data.warnings.map((w: string) => <Notice key={w} tone="terracotta">{w}</Notice>)}
      <Card pad={false}>
        <table>
          <thead><tr><th style={{ width: 24 }} /><th>Strategy</th><th style={{ textAlign: "right" }}>Target ({data.case})</th><th style={{ textAlign: "right" }}>Achieved</th><th style={{ textAlign: "right" }}>Budget used</th><th>Success metric (now)</th><th>Decision</th><th>Recommended next action</th></tr></thead>
          <tbody>
            {ranked.map((c: Row) => {
              const e = exps.find((x) => x.campaign_id === c.id);
              const inkind = c.type === "in_kind";
              const isOpen = open === c.id;
              return [
                <tr key={c.id} className="row cursor-pointer" onClick={() => setOpen(isOpen ? null : c.id)} aria-expanded={isOpen}>
                  <td>{isOpen ? <ChevronDown size={15} /> : <ChevronRight size={15} />}</td>
                  <td><div className="font-semibold">{c.rank}. {c.name}</div><div className="text-[11.5px] text-stone">{inkind ? <Badge tone="amber">cost saved — not cash</Badge> : "cash sponsorship"} · {c.owner} · Days {c.start_day}–{c.end_day}{c.status === "paused" && <> · <Badge tone="amber">paused</Badge></>}</div></td>
                  <td className="text-right num">{lakh(c.target)}</td>
                  <td className="text-right num"><b>{lakh(inkind ? c.committed_savings : c.cash_collected)}</b><div className="text-[11px] text-stone">{pct(c.achievement, 0)}{inkind ? " committed" : " collected"}</div></td>
                  <td className="text-right num"><span className={c.budget_utilization > 1 ? "text-terracotta font-semibold" : ""}>{rupees(c.spent)}</span><div className="text-[11px] text-stone">of {rupees(c.budget)}</div></td>
                  <td><b className="num">{e?.value_display ?? "—"}</b><div className="text-[11.5px] text-stone">{e?.metric_name}</div></td>
                  <td><DecisionBadge status={e?.status} /></td>
                  <td className="text-[12.5px] max-w-[260px]">{e?.action}</td>
                </tr>,
                isOpen && <tr key={c.id + "-d"}><td colSpan={8} className="bg-[#FBFAF7] !p-0"><StrategyDetail c={c} e={e} insights={insights.filter((i) => i.campaign_id === c.id)} all={data.campaigns} cap={data.budget_cap} /></td></tr>,
              ];
            })}
          </tbody>
        </table>
      </Card>
      {support && <div className="text-[12.5px] text-stone px-1">Plus <b>{support.name}</b>: {rupees(support.spent)} of {rupees(support.budget)} used. Cold email, standalone LinkedIn and dormant-lead revival are kept only as low-cost support — historically they produced 33 deals and 0 confirmations.</div>}
      <div className="grid grid-cols-3 gap-3 text-[12.5px]">
        {[["Total budget allocated", `${rupees(data.budget_total)} of ${rupees(data.budget_cap)}`, data.over_cap], ["Spent so far", rupees(data.spent_total), false], [`Cash strategy targets (${data.case})`, `${lakh(data.cash_target_sum)} = ${lakh(data.cash_target_overall)} overall target`, false]].map(([l, v, bad]) => (
          <div key={l as string} className={`bg-white border rounded-md px-3 py-2 ${bad ? "border-terracotta" : "border-line"}`}><div className="text-stone text-[11.5px]">{l}</div><div className="num font-semibold">{v}</div></div>))}
      </div>
      <Disclosure title="How the strategies were prioritized" hint="weights and trade-offs">
        <div className="grid grid-cols-2 gap-6 text-[12.5px]">
          <div className="space-y-1.5">{data.prioritization.criteria.map((c: Row) => <div key={c.key} className="flex items-center gap-2"><div className="w-[150px]">{c.label}</div><div className="flex-1"><Progress value={c.weight} max={0.5} /></div><b className="num w-10 text-right">{Math.round(c.weight * 100)}%</b></div>)}
            <p className="text-stone mt-2">{data.prioritization.note}</p></div>
          <div className="space-y-1.5">
            <p><b>Double down:</b> alumni & faculty introductions; aggregators once net cash after commission is proven.</p>
            <p><b>Test selectively:</b> in-kind cost substitution, talent & creator partnerships, inbound enquiries.</p>
            <p><b>Deprioritize:</b> cold email, standalone LinkedIn, dormant-lead revival (33 historical deals, 0 confirmed) — kept as low-cost support.</p>
            <p><b>Why in-kind is #3 although it is not cash:</b> it protects festival cash by replacing real planned spending, is fast and cheap (₹20K) — but it cannot raise the cash total, so it sits below the two strongest cash bets.</p>
          </div>
        </div>
      </Disclosure>
      <Disclosure title={`Decision log (${data.decisions.length})`} hint="scale / change / stop decisions with reasoning">
        <DataTable rows={data.decisions} empty="No decisions logged yet." cols={[
          { key: "d", header: "Date", render: (d) => fmtDate(d.decided_date) }, { key: "c", header: "Strategy", render: (d) => data.campaigns.find((c: Row) => c.id === d.campaign_id)?.name },
          { key: "x", header: "Decision", render: (d) => <StatusBadge value={d.decision} /> }, { key: "r", header: "Reasoning", render: (d) => <span className="text-[12.5px]">{d.reasoning}</span> },
        ]} />
      </Disclosure>
    </div>
  );
}

function StrategyDetail({ c, e, insights, all, cap }: { c: Row; e?: Row; insights: Row[]; all: Row[]; cap: number }) {
  const { bump } = useApp();
  const { data: opps } = useData<Row[]>("/api/active/opportunities" + qs({ campaign_id: c.id }));
  const [modal, setModal] = useState<string | null>(null);
  const [task, setTask] = useState<{ t: Row; key?: string } | null>(null);
  const toggle = async () => { await api.patch(`/api/active/campaigns/${c.id}`, { status: c.status === "paused" ? "active" : "paused" }); bump(); };
  const inkind = c.type === "in_kind";
  return (
    <div className="p-4 space-y-4 text-[12.5px]">
      <div className="grid grid-cols-3 gap-5">
        <div className="space-y-1.5">
          <div className="font-semibold text-[13px]">Experiment design</div>
          <div><span className="text-stone">Idea:</span> {c.objective}</div>
          {e && <div><span className="text-stone">Hypothesis:</span> {e.hypothesis}</div>}
          <div><span className="text-stone">Pilot:</span> {c.pilot}</div>
          {e && <div><span className="text-stone">Evaluation window:</span> started {fmtDate(e.start_date)}, review on {fmtDate(e.review_date)}{e.partners.length ? " · each partner judged on its own first 14 days" : ""}</div>}
          <div><span className="text-stone">Resources & owner:</span> {c.resources} · {c.owner} · Days {c.start_day}–{c.end_day}</div>
          <div><span className="text-stone">Targets:</span> base {lakh(c.base_target)} · stretch {lakh(c.stretch_target)} {inkind ? "(cost saved)" : "(cash)"}</div>
        </div>
        <div className="space-y-1.5">
          <div className="font-semibold text-[13px]">Leading indicator & thresholds</div>
          {e ? <>
            <div>{e.metric_name}: <b className="text-[15px] num">{e.value_display}</b> <span className="text-stone">(sample {e.sample_size}{e.min_sample ? `, need ≥ ${e.min_sample}${e.partners.length ? " per partner" : ""}` : ""})</span></div>
            <div className="flex gap-2 flex-wrap"><Badge tone="green">Scale {e.thresholds.scale}</Badge><Badge tone="amber">Change {e.thresholds.change}</Badge><Badge tone="terracotta">Stop {e.thresholds.stop}</Badge></div>
            <div><span className="text-stone">Primary business KPI:</span> {c.primary_kpi}</div>
            {e.secondary && <div className="text-stone">{e.secondary.name}: {e.secondary.display ?? ""} {e.secondary.detail}</div>}
            {e.breakdown?.length > 0 && <div><span className="text-stone">By segment:</span> {e.breakdown.map((b: Row) => `${b.segment} ${b.rate_display} (${b.meetings}/${b.qualified_matured})`).join(" · ")}</div>}
          </> : <div className="text-stone">No experiment configured.</div>}
        </div>
        <div className="space-y-1.5">
          <div className="font-semibold text-[13px]">Critical variables & risks</div>
          <div><span className="text-stone">Key risk:</span> {c.risk}</div>
          {e?.validate?.length > 0 && <div><span className="text-stone">Must validate before scaling:</span> {e!.validate.join(", ")}</div>}
          {e?.guardrails?.length > 0 && <div className="flex gap-1.5 flex-wrap">{e!.guardrails.map((g: Row) => <Badge key={g.name} tone={g.ok ? "green" : "terracotta"} title={g.detail}>{g.ok ? "✓" : "✗"} {g.name}</Badge>)}</div>}
          <div><span className="text-stone">Allocation:</span> {ALLOC[c.allocation] ?? c.allocation}</div>
        </div>
      </div>

      {e && <div className="border border-line rounded-md bg-white p-3">
        <div className="flex items-center gap-2 mb-1"><span className="font-semibold text-[13px]">Why the decision is</span> <DecisionBadge status={e.status} /></div>
        {e.explanation.map((x: string, n: number) => <div key={n}>• {x}</div>)}
        <div className="mt-1"><b>Recommended action:</b> {e.action}</div>
        {e.last_decision && <div className="text-stone mt-1">Last logged team decision: <b>{e.last_decision.decision}</b> on {fmtDate(e.last_decision.decided_date)} — {e.last_decision.reasoning}</div>}
      </div>}

      {e?.partners?.length > 0 && <div><div className="font-semibold text-[13px] mb-1">{c.key === "aggregators" ? "Agency-level performance" : "Talent-partner performance"}</div>
        <table className="bg-white"><thead><tr><th>Partner</th><th>14-day window</th><th style={{ textAlign: "right" }}>Qualified</th><th>Decision</th><th>Why</th></tr></thead><tbody>
          {e!.partners.map((p: Row) => <tr key={p.partner_id} className="row"><td><b>{p.partner}</b></td><td>{fmtDate(p.onboarded)} → {fmtDate(p.window_end)}</td><td className="text-right num">{p.qualified}</td><td><DecisionBadge status={p.status} />{p.blocked && <Badge tone="amber"> blocked by guardrail</Badge>}</td><td className="text-stone">{p.note}</td></tr>)}
        </tbody></table></div>}

      {insights.length > 0 && <div><div className="font-semibold text-[13px] mb-1">Recommendations for this strategy</div>
        {insights.map((i) => <div key={i.key} className="flex items-center justify-between gap-3 border-b border-[#ECEAE4] py-1.5"><div><Badge tone={i.severity === "high" ? "terracotta" : i.severity === "medium" ? "amber" : "grey"}>{i.severity}</Badge> {i.title} <span className="text-stone">— {i.observed}</span></div>
          {i.task_exists ? <Badge tone="green">Task {i.existing_task_id} open</Badge> : <Button size="sm" variant="primary" onClick={() => setTask({ t: i.task, key: i.key })}><ListPlus size={12} />Create task</Button>}</div>)}
      </div>}

      <div><div className="font-semibold text-[13px] mb-1">Sponsors and deals in this strategy ({opps?.length ?? "…"})</div>
        <div className="max-h-[220px] overflow-y-auto bg-white border border-line rounded-md">
          <DataTable rows={opps ?? []} empty="No deals yet." cols={[
            { key: "s", header: "Sponsor", render: (o) => o.sponsor }, { key: "st", header: "Stage", render: (o) => <StatusBadge value={o.stage} label={STAGES.find((s) => s.key === o.stage)?.label} /> },
            { key: "v", header: "Value", align: "right", render: (o) => rupees(o.stage === "signed" ? o.signed_value || o.proposed_value : o.proposed_value) }, { key: "p", header: "Partner", render: (o) => o.agency || o.talent || "—" }, { key: "o", header: "Owner", render: (o) => o.owner },
          ]} />
        </div>
      </div>

      <div className="flex flex-wrap gap-1.5">
        <Button size="sm" onClick={() => setModal("edit")}><Pencil size={12} />Edit strategy (owner, targets, budget)</Button>
        <Button size="sm" onClick={() => setModal("spend")}><Receipt size={12} />Record spend</Button>
        <Button size="sm" onClick={toggle}>{c.status === "paused" ? <><Play size={12} />Resume</> : <><Pause size={12} />Pause</>}</Button>
        {e && <Button size="sm" onClick={() => setModal("decide")}><Scale size={12} />Log scale/change/stop decision</Button>}
        <Button size="sm" onClick={() => setTask({ t: { title: `${c.name}: `, campaign_id: c.id, owner_id: c.owner_id, priority: "medium" } })}><ListPlus size={12} />New task</Button>
      </div>
      {modal === "edit" && <EditCampaign c={c} all={all} cap={cap} onClose={() => setModal(null)} />}
      {modal === "spend" && <SpendModal c={c} onClose={() => setModal(null)} />}
      {modal === "decide" && <DecisionModal c={c} onClose={() => setModal(null)} />}
      {task && <TaskModal initial={task.t} insightKey={task.key} onClose={() => setTask(null)} />}
    </div>
  );
}

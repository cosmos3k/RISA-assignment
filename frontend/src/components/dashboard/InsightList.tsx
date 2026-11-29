import { useState } from "react";
import { Link } from "react-router-dom";
import { ChevronDown, ChevronRight, ListPlus, Check } from "lucide-react";
import { Badge, Button, Empty } from "../shared/ui";
import TaskModal from "../forms/TaskModal";
import { Row } from "../../types";
import { cx } from "../shared/ui";

const SEV: Record<string, string> = { high: "bg-terracotta", medium: "bg-amber", low: "bg-line" };
const KIND_LABEL: Record<string, string> = { experiment: "Strategy test", partner: "Partner", guardrail: "Target at risk", velocity: "Stalled deal", payment: "Payment", budget: "Budget", inkind: "In-kind delivery", commission: "Commission", hygiene: "Data hygiene", campaign: "Underperforming" };

export function linkFor(i: Row): string {
  if (i.kind === "velocity" && i.opportunity_id) return `/sponsors?open=${i.opportunity_id}`;
  if (i.kind === "payment") return "/revenue";
  if (i.kind === "inkind") return "/revenue?section=inkind";
  if (["experiment", "partner", "campaign", "budget", "commission"].includes(i.kind)) return i.campaign_id ? `/strategies?open=${i.campaign_id}` : "/strategies";
  if (i.kind === "hygiene") return "/sponsors";
  return "/actions";
}

export default function InsightList({ insights, limit, compact }: { insights: Row[]; limit?: number; compact?: boolean }) {
  const [open, setOpen] = useState<string | null>(null);
  const [task, setTask] = useState<Row | null>(null);
  const list = limit ? insights.slice(0, limit) : insights;
  if (!list.length) return <Empty>No active insights — all guardrails are within thresholds.</Empty>;
  return (
    <>
      <ul className="divide-y divide-[#ECEAE4]">
        {list.map((i) => (
          <li key={i.key} className={cx("py-2.5 flex gap-3", compact && "flex-wrap")}>
            <div className={cx("w-1 rounded shrink-0", SEV[i.severity])} aria-hidden />
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <Badge tone={i.severity === "high" ? "terracotta" : i.severity === "medium" ? "amber" : "grey"}>{KIND_LABEL[i.kind] ?? i.kind}</Badge>
                <span className="font-medium">{i.title}</span>
              </div>
              <div className="text-[12.5px] text-stone mt-0.5"><b className="text-ink/80">What we see:</b> {i.observed} · <b className="text-ink/80">Rule:</b> {i.threshold}</div>
              {(open === i.key || !compact) && (
                <div className="mt-1.5 text-[12.5px] space-y-1">
                  <div>{i.why}</div>
                  <div><b>Suggested action:</b> {i.action}</div>
                  {i.records?.length > 0 && <div className="text-stone"><b className="text-ink/80">Records:</b> {i.records.slice(0, 6).map((r: Row) => r.label).join(" · ")}{i.records.length > 6 ? ` +${i.records.length - 6} more` : ""}</div>}
                </div>
              )}
            </div>
            <div className={cx("flex items-start gap-1.5 shrink-0", compact && "w-full pl-4")}>
              {compact && <Button variant="ghost" size="sm" onClick={() => setOpen(open === i.key ? null : i.key)} aria-label="Toggle details">{open === i.key ? <ChevronDown size={14} /> : <ChevronRight size={14} />}</Button>}
              <Link to={linkFor(i)}><Button size="sm">View</Button></Link>
              {i.task_exists ? <Badge tone="green" title={`Open task ${i.existing_task_id}`}><Check size={11} className="mr-1" />Task {i.existing_task_id}</Badge> : <Button size="sm" variant="primary" onClick={() => setTask(i)}><ListPlus size={13} />Create task</Button>}
            </div>
          </li>
        ))}
      </ul>
      {task && <TaskModal initial={task.task} insightKey={task.key} onClose={() => setTask(null)} />}
    </>
  );
}

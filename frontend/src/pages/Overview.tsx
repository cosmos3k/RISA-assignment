import { Link } from "react-router-dom";
import { useApp, useData } from "../hooks/useApp";
import { Badge, Card, ErrorBox, Info, Loading, Notice, PageHeader, Progress, StatusBadge } from "../components/shared/ui";
import { Kpi } from "../components/dashboard/Kpi";
import { CampaignBars, CashTrajectory, FunnelBars, HistTimeline } from "../components/charts/charts";
import InsightList from "../components/dashboard/InsightList";
import { DataTable } from "../components/shared/DataTable";
import { lakh, num, pct, rupees } from "../utils/format";
import { qs } from "../services/api";
import { Row } from "../types";

export default function Overview() {
  const { mode } = useApp();
  return mode === "active" ? <ActiveOverview /> : <HistoricalOverview />;
}

function ActiveOverview() {
  const { data: o, loading, error, reload } = useData<Row>("/api/active/overview");
  if (loading) return <Loading />;
  if (error || !o) return <ErrorBox error={error ?? "No data"} onRetry={reload} />;
  const k = o.kpis, f = o.forecast;
  const caseLabel = o.case === "stretch" ? "stretch" : "base";
  const cashCamps = o.campaigns.filter((c: Row) => c.type === "cash");
  const ik = o.campaigns.find((c: Row) => c.type === "in_kind");
  const bars = cashCamps.filter((c: Row) => c.target > 0).map((c: Row) => ({ short: `#${c.rank} ${c.name.split(/[ &-]/)[0]}`, target: c.target, collected: c.cash_collected, forecast: c.forecast }));
  const tone = (x: number | null) => (x === null ? undefined : x >= 0.9 ? "good" : x >= 0.6 ? "warn" : "bad");
  return (
    <div className="space-y-4">
      <PageHeader title="Campaign overview" subtitle={<>Day {o.campaign_day} of {o.campaign_days} · {o.days_to_festival} days to festival · vs <b>{caseLabel}</b> target {lakh(o.target_cash)}</>} />
      <div className="grid grid-cols-6 gap-3">
        <Kpi emphasis label="Gross cash collected" value={lakh(k.gross_verified_cash)} sub={`of ${lakh(o.target_cash)} target`} info="Verified receipts dated on/before the as-of date and before festival opening. Scheduled or confirmed amounts never count." />
        <Kpi label="Target achievement" value={pct(k.target_achievement)} sub={<Progress value={k.target_achievement} />} info="Cash collected / selected target." />
        <Kpi label="Projected final cash" value={lakh(k.projected_final_cash)} tone={tone(k.projected_vs_target)} sub={`${pct(k.projected_vs_target, 0)} of ${caseLabel} target`} info="Collected + expected collections from the current pipeline (stage probability × collection rate). Excludes in-kind." />
        <Kpi label="Signed cash value" value={lakh(k.signed_cash_value)} sub="Contract value, not cash" info="Sum of signed cash opportunities. Excludes in-kind." />
        <Kpi label="Outstanding receivables" value={lakh(k.outstanding_receivables)} sub={k.overdue_payment_count ? `${k.overdue_payment_count} overdue · ${lakh(k.overdue_amount)}` : "none overdue"} tone={k.overdue_payment_count ? "warn" : undefined} info="Signed cash value less verified receipts." />
        <Kpi label="Net cash after commissions" value={lakh(k.net_cash_after_commission)} sub={`commission accrued ${rupees(k.commission_accrued)}`} info="Gross verified cash less aggregator commission accrued on attributable verified receipts." />
      </div>
      <div className="grid grid-cols-4 gap-3">
        <Kpi label="In-kind savings committed (not cash)" value={lakh(k.inkind_committed)} sub={`target ${lakh(o.inkind_target)}`} info="Confirmed, usable commitments capped at the planned expense they replace." />
        <Kpi label="In-kind savings realized (not cash)" value={lakh(k.inkind_realized)} sub="delivered & expenditure avoided" />
        <Kpi label="Direct campaign spend" value={lakh(k.direct_campaign_spend)} sub={`of ${lakh(150000)} budget`} />
        <Kpi label="Net after commission and spend" value={lakh(k.net_cash_after_commission_and_spend)} />
      </div>

      <div className="grid grid-cols-5 gap-4">
        <Card className="col-span-3" title="Sponsorship funnel" subtitle={`Actual vs ${caseLabel}-case plan. Conversion rates compare actual vs exact plan ratios.`}>
          <FunnelBars stages={o.funnel.stages} cashLabel={`${rupees(k.gross_verified_cash)} of ${rupees(o.target_cash)}`} />
          {o.bottleneck && <div className="mt-3"><Notice tone="amber">Largest observable bottleneck: <b>{o.bottleneck.stage}</b> — actual conversion {pct(o.bottleneck.conv_actual)} vs plan {pct(o.bottleneck.conv_plan)} ({pct(o.bottleneck.ratio, 0)} of plan).</Notice></div>}
        </Card>
        <Card className="col-span-2" title="Forecast and target gap" subtitle="Current-pipeline forecast">
          <dl className="text-[13px] space-y-1.5">
            {[["Cash already collected", f.actual], ["+ Expected from signed outstanding", f.expected_signed_outstanding], ["+ Expected from open pipeline", f.expected_pipeline]].map(([l, v]) => (
              <div key={l as string} className="flex justify-between"><dt className="text-stone">{l}</dt><dd className="num">{rupees(v as number)}</dd></div>
            ))}
            <div className="flex justify-between border-t border-line pt-1.5 font-semibold"><dt>Projected final cash</dt><dd className="num">{rupees(f.forecast_total)}</dd></div>
            <div className="flex justify-between"><dt className="text-stone">Selected target ({caseLabel})</dt><dd className="num">{rupees(f.target)}</dd></div>
            <div className="flex justify-between"><dt className="text-stone">Gap to target</dt><dd className={`num font-semibold ${f.gap_to_target > 0 ? "text-terracotta" : "text-forest"}`}>{f.gap_to_target > 0 ? rupees(f.gap_to_target) + " short" : rupees(-f.gap_to_target) + " ahead"}</dd></div>
            <div className="flex justify-between text-[12px]"><dt className="text-stone">Excluded (due on/after festival)<Info text="Deals and payments expected on or after festival opening cannot count toward pre-festival cash." /></dt><dd className="num text-stone">{rupees(f.excluded_after_festival)}</dd></div>
          </dl>
          {f.pipeline_health_breached && <div className="mt-3"><Notice tone="terracotta">Pipeline health guardrail: forecast is {pct(f.vs_base, 0)} of the base target (trigger &lt; 90%).</Notice></div>}
        </Card>
      </div>

      <div className="grid grid-cols-5 gap-4">
        <Card className="col-span-3" title="Cash collection trajectory" subtitle="Actual = verified receipts. Planned = assumed collection curve × target. Projected = straight-line to forecast.">
          <CashTrajectory data={o.trajectory} today={o.campaign_day} />
        </Card>
        <Card className="col-span-2" title="Campaign contribution (cash)" subtitle="Target vs collected vs forecast">
          <CampaignBars rows={bars} />
        </Card>
      </div>

      <Card title="Campaign performance" subtitle="Cash-generating bets. In-kind savings are shown separately and never counted as cash." actions={<Link className="text-forest text-[12.5px] underline" to="/campaigns">Manage campaigns</Link>} pad={false}>
        <DataTable rows={cashCamps} cols={[
          { key: "r", header: "#", render: (c) => c.rank ?? "—", width: "30px" },
          { key: "n", header: "Campaign", render: (c) => <div><div className="font-medium">{c.name}</div><div className="text-[11.5px] text-stone">{c.owner}</div></div> },
          { key: "t", header: `Target (${caseLabel})`, align: "right", render: (c) => (c.target ? lakh(c.target) : "—") },
          { key: "c", header: "Cash collected", align: "right", render: (c) => lakh(c.cash_collected) },
          { key: "a", header: "Achievement", align: "right", render: (c) => pct(c.achievement, 0) },
          { key: "f", header: "Forecast", align: "right", render: (c) => lakh(c.forecast) },
          { key: "q", header: "Qualified opps", align: "right", render: (c) => c.qualified_opportunities },
          { key: "s", header: "Signed", align: "right", render: (c) => c.signed_deals },
          { key: "b", header: "Budget used", align: "right", render: (c) => <span className={c.budget_utilization > 1 ? "text-terracotta font-medium" : ""}>{pct(c.budget_utilization, 0)}</span> },
          { key: "n2", header: "Net cash", align: "right", render: (c) => lakh(c.net_cash) },
          { key: "k", header: "Leading KPI", render: (c) => c.leading_kpi ? <div><div className="num">{c.leading_kpi.display}</div></div> : "—" },
          { key: "st", header: "Decision", render: (c) => c.experiment_status ? <StatusBadge value={c.experiment_status} label={c.recommendation} /> : <span className="text-stone">—</span> },
        ]} />
        {ik && (
          <div className="border-t border-line bg-[#FBFAF7] px-3 py-2.5 text-[12.5px] flex items-center gap-4">
            <Badge tone="amber">In-kind (not cash)</Badge><b>#{ik.rank} {ik.name}</b>
            <span>target {lakh(ik.target)}</span><span>committed <b>{lakh(ik.committed_savings)}</b> ({pct(ik.achievement, 0)})</span><span>realized <b>{lakh(ik.realized_savings)}</b></span>
            <span>budget used {pct(ik.budget_utilization, 0)}</span>{ik.leading_kpi && <span>coverage {ik.leading_kpi.display}</span>}{ik.experiment_status && <StatusBadge value={ik.experiment_status} label={ik.recommendation} />}
          </div>
        )}
      </Card>

      <Card title="Actionable insights" subtitle="Performance Insights (deterministic rules from the experimentation framework — not AI). Every item can become a task." actions={<Link className="text-forest text-[12.5px] underline" to="/experiments">All insights & experiments</Link>}>
        <InsightList insights={o.insights} limit={8} compact />
      </Card>
    </div>
  );
}

function HistoricalOverview() {
  const { hCutoff } = useApp();
  const { data: s, loading, error, reload } = useData<Row>("/api/historical/summary" + qs({ cutoff: hCutoff }));
  const { data: cm } = useData<Row>("/api/historical/campaigns" + qs({ cutoff: hCutoff }));
  const { data: tl } = useData<Row[]>("/api/historical/timeline" + qs({ cutoff: hCutoff }));
  if (loading) return <Loading />;
  if (error || !s) return <ErrorBox error={error ?? "No data"} onRetry={reload} />;
  const k = s.kpis, t = s.targets;
  const stages = s.funnel.map((f: Row, i: number) => ({ key: f.stage, label: `${f.stage} · ${f.level}-level`, actual: f.count, plan: 0, conv_actual: i ? f.count / s.funnel[i - 1].count : undefined, conv_plan: null }));
  return (
    <div className="space-y-4">
      <PageHeader title="Historical analysis — CampusFest 2025" subtitle={<>Original workbook · snapshot through end of <b>{s.cutoff.slice(0, 10)}</b> IST · read-only</>} />
      <Notice tone="grey">Confirmed value is a reported partnership amount, <b>not cash received</b>. The source has no bank-receipt data, so verified cash received is shown as <b>N/A</b>, not zero. Funnel stages mix brand-level and opportunity-level counts (directional).</Notice>
      <div className="grid grid-cols-6 gap-3">
        <Kpi label="Brand prospects" value={num(k.brands)} sub={`${num(k.contacts)} contacts`} />
        <Kpi label="Conversations" value={num(s.funnel[3].count)} sub="brands with a positive reply" info="Brand-level count of brands whose contact replied positively." />
        <Kpi label="Cash proposals" value={num(s.funnel[4].count)} sub="opportunities at proposal stage or later" />
        <Kpi emphasis label="Confirmed cash deals" value={num(k.confirmed_cash_deals)} sub={`${k.confirmed_inkind_deals} in-kind confirmed separately`} />
        <Kpi label="Confirmed cash-type value" value={lakh(k.confirmed_cash_value_inr)} sub={`avg ${lakh(k.avg_confirmed_cash_deal_inr)} · max ${lakh(k.max_confirmed_cash_deal_inr)}`} info="Reported confirmed amount for cash-type opportunities. Not proof of bank receipt." />
        <Kpi label="Verified cash received" value="N/A" sub="not recorded in source" tone="warn" />
      </div>
      <div className="grid grid-cols-4 gap-3">
        <Kpi label="Median opportunity → confirmation" value={`${k.median_confirmation_days} days`} info="Median days from opportunity creation to first confirmed stage (confirmed opportunities)." />
        <Kpi label="Campaign window" value={`${k.window_days} days`} info="History start to event opening." />
        <Kpi label={`Qualified brands vs goal (${t.version ?? "n/a"})`} value={`${t.qualified_brands_actual} / ${t.qualified_brands_goal ?? "N/A"}`} sub={pct(t.qualified_brands_goal ? t.qualified_brands_actual / t.qualified_brands_goal : null, 0)} />
        <Kpi label="Confirmed partnerships vs goal (all support types)" value={`${t.confirmed_partnerships_actual} / ${t.confirmed_partnerships_goal ?? "N/A"}`} sub={pct(t.confirmed_partnerships_goal ? t.confirmed_partnerships_actual / t.confirmed_partnerships_goal : null, 0)} />
      </div>
      <div className="grid grid-cols-5 gap-4">
        <Card className="col-span-2" title="Historical funnel" subtitle="Directional; levels differ"><FunnelBars stages={stages} /></Card>
        <Card className="col-span-3" title="Progress vs dated targets" subtitle="Weekly snapshots. Dashed = goal in force at that date.">{tl ? <HistTimeline data={tl} /> : <Loading />}</Card>
      </div>
      <Card title="Acquisition campaign comparison" subtitle="Association only — the originating campaign recorded on each opportunity does not prove causation." pad={false}
        actions={cm && <Badge tone={cm.deprioritized_check.verified ? "green" : "amber"}>Slide 2 check: Email + LinkedIn + Revival = {cm.deprioritized_check.opportunities} opps, {cm.deprioritized_check.confirmed} confirmed</Badge>}>
        {!cm ? <Loading /> : <DataTable rows={cm.campaigns} cols={[
          { key: "id", header: "ID", render: (c) => c.campaign_id }, { key: "n", header: "Campaign", render: (c) => <b>{c.name}</b> }, { key: "ch", header: "Channel", render: (c) => c.channel },
          { key: "b", header: "Brands reached", align: "right", render: (c) => c.brands_reached }, { key: "p", header: "Positive-reply brands", align: "right", render: (c) => c.positive_reply_brands },
          { key: "m", header: "Meetings held", align: "right", render: (c) => c.meetings_held }, { key: "o", header: "Opps", align: "right", render: (c) => c.opportunities },
          { key: "pr", header: "Proposals", align: "right", render: (c) => c.proposals }, { key: "cf", header: "Confirmed (all)", align: "right", render: (c) => <b>{c.confirmed_all}</b> },
          { key: "cc", header: "Confirmed cash", align: "right", render: (c) => c.confirmed_cash }, { key: "v", header: "Cash-type value", align: "right", render: (c) => lakh(c.confirmed_cash_value_inr) },
          { key: "va", header: "All-support value", align: "right", render: (c) => lakh(c.confirmed_all_support_value_inr) }, { key: "r", header: "Opp → confirmed", align: "right", render: (c) => pct(c.opp_to_confirmed_rate, 0) },
        ]} />}
      </Card>
    </div>
  );
}

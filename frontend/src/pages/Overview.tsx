import { Link } from "react-router-dom";
import { ArrowRight, IndianRupee, ListChecks, Compass } from "lucide-react";
import { useData } from "../hooks/useApp";
import { Badge, Button, Card, DecisionBadge, Disclosure, ErrorBox, Loading, Notice, PageHeader, Progress } from "../components/shared/ui";
import { Kpi } from "../components/dashboard/Kpi";
import { CampaignBars, CashTrajectory, FunnelBars } from "../components/charts/charts";
import InsightList from "../components/dashboard/InsightList";
import { lakh, pct, rupees } from "../utils/format";
import { Row } from "../types";

export default function Overview() {
  const { data: o, loading, error, reload } = useData<Row>("/api/active/overview");
  if (loading) return <Loading label="Loading campaign overview…" />;
  if (error || !o) return <ErrorBox error={error ?? "No data returned"} onRetry={reload} />;
  const k = o.kpis, f = o.forecast;
  const caseLabel = o.case === "stretch" ? "Stretch" : "Base";
  const gap = f.gap_to_target;
  const strategies = o.campaigns.filter((c: Row) => c.rank);
  const onTrack = k.projected_vs_target >= 0.9;
  return (
    <div className="space-y-4 max-w-[1280px]">
      <PageHeader title="Are we on track?" subtitle={<>Day {o.campaign_day} of {o.campaign_days} · {o.days_to_festival} days until the festival · measured against the <b>{caseLabel.toLowerCase()}</b> cash target</>} />

      <div className="grid grid-cols-4 gap-3">
        <Kpi emphasis label="Cash collected (verified)" value={lakh(k.gross_verified_cash)} sub={<><Progress value={k.target_achievement} /><span className="block mt-1">{pct(k.target_achievement, 0)} of target</span></>}
          info="Money actually received and verified against the bank, dated before the festival. Signed contracts and scheduled payments are NOT counted until the money arrives." />
        <Kpi label={`${caseLabel} cash target`} value={lakh(o.target_cash)} sub={o.case === "base" ? "30 deals × ₹1.10L × 85% collected" : "42 deals × ₹1.25L × 90% collected"} info="Pre-festival cash target from the strategy presentation (Slide 1)." />
        <Kpi label="Projected cash by festival" value={lakh(k.projected_final_cash)} tone={onTrack ? "good" : k.projected_vs_target >= 0.6 ? "warn" : "bad"} sub={`${pct(k.projected_vs_target, 0)} of target`}
          info="Cash already collected + the cash we expect from signed deals and the open pipeline, weighted by how likely each deal is to close. In-kind savings are excluded." />
        <Kpi label={gap > 0 ? "Forecast shortfall" : "Forecast surplus"} value={lakh(Math.abs(gap))} tone={gap > 0 ? "bad" : "good"} sub={gap > 0 ? "more cash needed to hit target" : "ahead of target"} info="Target minus projected cash." />
      </div>

      {f.pipeline_health_breached && <Notice tone="terracotta"><b>Off track:</b> projected cash is {pct(f.vs_base, 0)} of the base target (our alarm threshold is 90%).{o.bottleneck && <> The weakest funnel step is <b>{o.bottleneck.stage.toLowerCase()}</b> — {pct(o.bottleneck.conv_actual, 0)} conversion vs {pct(o.bottleneck.conv_plan, 0)} planned.</>}</Notice>}

      <div className="grid grid-cols-5 gap-4">
        <Card className="col-span-3" title="Sponsorship funnel" subtitle={`How many sponsors reached each step so far, vs the full-campaign ${caseLabel.toLowerCase()} plan`}>
          <FunnelBars stages={o.funnel.stages} cashLabel={`${rupees(k.gross_verified_cash)} of ${rupees(o.target_cash)}`} />
        </Card>
        <Card className="col-span-2" title="Top 3 issues needing attention" subtitle="From the rule-based Performance Insights engine (not AI)" actions={<Link to="/actions" className="text-forest text-[12.5px] underline">All actions</Link>}>
          <InsightList insights={o.insights} limit={3} compact />
        </Card>
      </div>

      <Card title="Growth strategy performance" subtitle="The five bets from the strategy presentation. In-kind is cost saved, not cash." actions={<Link to="/strategies" className="text-forest text-[12.5px] underline">Open Growth Strategies</Link>} pad={false}>
        <table>
          <thead><tr><th>#</th><th>Strategy</th><th style={{ textAlign: "right" }}>Target</th><th style={{ textAlign: "right" }}>Achieved so far</th><th style={{ width: 160 }}>Progress</th><th style={{ textAlign: "right" }}>Projected</th><th>Decision</th></tr></thead>
          <tbody>
            {strategies.map((c: Row) => {
              const inkind = c.type === "in_kind";
              const actual = inkind ? c.committed_savings : c.cash_collected;
              return (
                <tr key={c.id} className="row">
                  <td>{c.rank}</td>
                  <td><b>{c.name}</b> {inkind && <Badge tone="amber">cost saved, not cash</Badge>}</td>
                  <td className="text-right num">{lakh(c.target)}</td>
                  <td className="text-right num">{lakh(actual)}{inkind && <span className="text-stone text-[11.5px]"> committed</span>}</td>
                  <td><Progress value={c.achievement} /></td>
                  <td className="text-right num">{lakh(c.forecast)}</td>
                  <td><DecisionBadge status={c.experiment_status} /></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </Card>

      <div className="flex gap-2 flex-wrap">
        <Link to="/strategies"><Button><Compass size={14} />Review strategy decisions</Button></Link>
        <Link to="/revenue?action=receipt"><Button><IndianRupee size={14} />Record a payment</Button></Link>
        <Link to="/actions"><Button variant="primary"><ListChecks size={14} />Open Action Center <ArrowRight size={14} /></Button></Link>
      </div>

      <Disclosure title="More metrics" hint="signed value, receivables, commissions, in-kind, spend, forecast breakdown, cash trajectory">
        <div className="grid grid-cols-4 gap-3">
          <Kpi label="Signed cash value" value={lakh(k.signed_cash_value)} sub="contracts — not yet cash" />
          <Kpi label="Outstanding receivables" value={lakh(k.outstanding_receivables)} sub={k.overdue_payment_count ? `${k.overdue_payment_count} payments overdue (${lakh(k.overdue_amount)})` : "none overdue"} tone={k.overdue_payment_count ? "warn" : undefined} />
          <Kpi label="Net cash after agency commission" value={lakh(k.net_cash_after_commission)} sub={`commission ${rupees(k.commission_accrued)}`} />
          <Kpi label="In-kind savings (not cash)" value={lakh(k.inkind_realized)} sub={`realized · ${lakh(k.inkind_committed)} committed of ${lakh(o.inkind_target)}`} />
        </div>
        <div className="grid grid-cols-5 gap-4 mt-4">
          <div className="col-span-2 text-[13px] space-y-1.5">
            <div className="font-semibold mb-1">How the projection is built</div>
            {[["Cash already collected", f.actual], ["+ expected from signed deals still to pay", f.expected_signed_outstanding], ["+ expected from open deals (probability-weighted)", f.expected_pipeline]].map(([l, v]) => <div key={l as string} className="flex justify-between"><span className="text-stone">{l}</span><span className="num">{rupees(v as number)}</span></div>)}
            <div className="flex justify-between border-t border-line pt-1.5 font-semibold"><span>Projected cash by festival</span><span className="num">{rupees(f.forecast_total)}</span></div>
            <div className="flex justify-between text-[12px] text-stone"><span>Left out: payments due on/after festival day</span><span className="num">{rupees(f.excluded_after_festival)}</span></div>
            <div className="flex justify-between text-[12px] text-stone"><span>Direct campaign spend so far</span><span className="num">{rupees(k.direct_campaign_spend)} of ₹1,50,000</span></div>
          </div>
          <div className="col-span-3"><div className="font-semibold text-[13px] mb-1">Cash collected over time</div><CashTrajectory data={o.trajectory} today={o.campaign_day} /></div>
        </div>
        <div className="mt-4"><div className="font-semibold text-[13px] mb-1">Cash strategies: target vs collected vs projected</div>
          <CampaignBars rows={o.campaigns.filter((c: Row) => c.type === "cash" && c.target > 0).map((c: Row) => ({ short: `#${c.rank} ${c.name.split(/[ &-]/)[0]}`, target: c.target, collected: c.cash_collected, forecast: c.forecast }))} />
        </div>
      </Disclosure>
    </div>
  );
}

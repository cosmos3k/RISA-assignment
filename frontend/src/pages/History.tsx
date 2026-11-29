import { useState } from "react";
import { useData } from "../hooks/useApp";
import { qs } from "../services/api";
import { Badge, Card, Disclosure, ErrorBox, Loading, Notice, PageHeader, StatusBadge } from "../components/shared/ui";
import { Kpi } from "../components/dashboard/Kpi";
import { FunnelBars, HistTimeline, SimpleBars, C } from "../components/charts/charts";
import { DataTable } from "../components/shared/DataTable";
import { Modal } from "../components/shared/Modal";
import { Input } from "../components/forms/Fields";
import { fmtDate, lakh, num, pct, rupees, titleCase } from "../utils/format";
import { Row } from "../types";

const LINK: Record<string, string> = {
  "Warm Partner Introductions": "→ informed Strategy 1, Alumni & Faculty introductions (trusted introductions convert; we do not assume they were alumni-led)",
  "Creator Network Referrals": "→ informed Strategy 4, Talent & Creator partnerships",
  "Partner Interest Form": "→ informed Strategy 5, Inbound sponsorship acquisition",
  "Brand Discovery Email": "→ deprioritized (kept as low-cost support)", "Brand Leader LinkedIn": "→ deprioritized (kept as low-cost support)", "Past Conversation Revival": "→ deprioritized (kept as low-cost support)",
};

export default function HistoryPage() {
  const [cutoff, setCutoff] = useState("");
  const { data: s, loading, error, reload } = useData<Row>("/api/historical/summary" + qs({ cutoff }));
  const { data: cm } = useData<Row>("/api/historical/campaigns" + qs({ cutoff }));
  const { data: tl } = useData<Row[]>("/api/historical/timeline" + qs({ cutoff }));
  if (loading) return <Loading label="Loading CampusFest 2025 data…" />;
  if (error || !s) return <ErrorBox error={error ?? "No data"} onRetry={reload} />;
  const k = s.kpis;
  const stages = s.funnel.filter((_: Row, i: number) => [0, 3, 4, 5].includes(i)).map((f: Row, i: number, arr: Row[]) => ({ key: f.stage, label: f.stage, actual: f.count, plan: 0, conv_actual: i ? f.count / arr[i - 1].count : undefined, conv_plan: null }));
  const camps: Row[] = cm?.campaigns ?? [];
  const strong = camps.filter((c) => c.confirmed_all > 0);
  return (
    <div className="space-y-4 max-w-[1280px]">
      <PageHeader title="Historical Analysis — CampusFest 2025" subtitle="What the original sponsor dataset tells us, and how it shaped the five strategies. Read-only."
        actions={<label className="flex items-center gap-1.5 text-[12px] text-stone" title="Show the data as it stood at the end of this day (India time). Nothing after it is used.">Snapshot as of<Input type="date" min="2025-01-15" max="2025-04-20" value={cutoff} onChange={(e) => setCutoff(e.target.value)} className="!w-[140px] !py-1" />{cutoff && <button className="text-forest underline" onClick={() => setCutoff("")}>latest</button>}</label>} />
      <Notice tone="grey">Source: <i>Sponsor Dataset.xlsx</i> (fictional CampusFest 2025, 15 Jan – 20 Apr 2025), showing data through <b>{s.cutoff.slice(0, 10)}</b>. "Confirmed value" is the reported sponsorship amount — <b>the dataset has no payment receipts</b>, so cash actually received is unknown (N/A), not zero. This data is never mixed with the simulated CampusFest Mumbai campaign.</Notice>
      <div className="grid grid-cols-4 gap-3">
        <Kpi label="Confirmed cash deals" value={num(k.confirmed_cash_deals)} sub={`from ${num(k.brands)} brand prospects · plus ${k.confirmed_inkind_deals} in-kind`} />
        <Kpi emphasis label="Confirmed cash sponsorship value" value={lakh(k.confirmed_cash_value_inr)} sub={`in-kind confirmed separately: ${lakh(k.confirmed_inkind_value_inr)}`} info="Reported confirmed value of cash-type deals. Not proof of money received." />
        <Kpi label="Average cash deal" value={lakh(k.avg_confirmed_cash_deal_inr)} sub={`largest ${lakh(k.max_confirmed_cash_deal_inr)} · median ${k.median_confirmation_days} days to confirm`} />
        <Kpi label="Cash actually received" value="N/A" tone="warn" sub="not recorded in the dataset" />
      </div>
      <div className="grid grid-cols-5 gap-4">
        <Card className="col-span-2" title="Historical sponsorship funnel" subtitle="Brand-level and deal-level steps mixed — directional"><FunnelBars stages={stages} /></Card>
        <Card className="col-span-3" title="Key findings that shaped the strategy">
          <ul className="text-[12.5px] space-y-1.5 list-disc pl-5">
            <li><b>Trusted channels won.</b> {strong.map((c) => `${c.name} (${c.confirmed_all}/${c.opportunities} confirmed)`).join(", ")} produced every confirmed partnership. → Strategies 1, 4 and 5 build on introductions, creator networks and inbound interest.</li>
            <li><b>Cold outreach did not convert.</b> Email, LinkedIn and dormant-lead revival: {cm?.deprioritized_check.opportunities ?? "…"} deals, {cm?.deprioritized_check.confirmed ?? "…"} confirmed. → Deprioritized to low-cost support.</li>
            <li><b>Deal size:</b> cash deals averaged {lakh(k.avg_confirmed_cash_deal_inr)} (max {lakh(k.max_confirmed_cash_deal_inr)}). → Plan assumes ₹1.10L base / ₹1.25L stretch; the ₹3L title package is above anything seen and must be validated.</li>
            <li><b>Speed:</b> median {k.median_confirmation_days} days from deal creation to confirmation. → A deal sitting more than 14 days in one stage is flagged as stalled.</li>
            <li><b>In-kind exists but is not cash:</b> {k.confirmed_inkind_deals} in-kind confirmations ({lakh(k.confirmed_inkind_value_inr)}). → In-kind became its own strategy (#3), measured as cost saved.</li>
            <li><b>No receipts in the data:</b> confirmed ≠ collected. → The new plan tracks verified payments explicitly and assumes 85–90% is collected before the festival.</li>
          </ul>
        </Card>
      </div>
      <Card title="Campaign comparison" subtitle="Which acquisition campaign each deal came from. This shows association, not proof of cause." pad={false}>
        <div className="px-4"><SimpleBars data={camps.map((c) => ({ name: c.name.split(" ").slice(0, 2).join(" "), value: c.confirmed_cash_value_inr, zero: c.confirmed_all === 0 }))} dataKey="value" nameKey="name" fmt={(v) => lakh(v)} highlight={(r) => (r.zero ? C.terracotta : C.forest)} height={180} /></div>
        <DataTable rows={camps.map((c) => ({ ...c, id: c.campaign_id }) as Row)} cols={[
          { key: "n", header: "Campaign", render: (c) => <div><b>{c.name}</b><div className="text-[11.5px] text-stone">{LINK[c.name]}</div></div> },
          { key: "o", header: "Deals", align: "right", render: (c) => c.opportunities }, { key: "cf", header: "Confirmed (all)", align: "right", render: (c) => <b>{c.confirmed_all}</b> },
          { key: "r", header: "Deal → confirmed", align: "right", render: (c) => pct(c.opp_to_confirmed_rate, 0) }, { key: "cc", header: "Cash deals", align: "right", render: (c) => c.confirmed_cash },
          { key: "v", header: "Cash value", align: "right", render: (c) => lakh(c.confirmed_cash_value_inr) }, { key: "iv", header: "In-kind value", align: "right", render: (c) => lakh(c.confirmed_inkind_value_inr) },
        ]} />
      </Card>
      <Disclosure title="Progress against the dated targets" hint="weekly snapshots vs the launch and revised plans">
        {tl ? <HistTimeline data={tl} /> : <Loading />}
        <div className="text-[12.5px] mt-2">Latest target ({s.targets.version}): qualified brands {s.targets.qualified_brands_actual} / {s.targets.qualified_brands_goal} · confirmed partnerships {s.targets.confirmed_partnerships_actual} / {s.targets.confirmed_partnerships_goal}</div>
      </Disclosure>
      <Disclosure title="Browse historical brands" hint={`${k.brands} brands, ${k.contacts} contacts`}><BrandBrowser cutoff={cutoff} /></Disclosure>
      <Disclosure title="Browse historical deals" hint={`${k.opportunities} opportunities, latest state at the snapshot`}><OppBrowser cutoff={cutoff} /></Disclosure>
    </div>
  );
}

function BrandBrowser({ cutoff }: { cutoff: string }) {
  const [search, setSearch] = useState(""); const [sel, setSel] = useState<string | null>(null);
  const { data, loading } = useData<Row[]>("/api/historical/brands" + qs({ search, cutoff }));
  const { data: d } = useData<Row>(sel ? `/api/historical/brands/${sel}` + qs({ cutoff }) : null);
  return (
    <div>
      <Input placeholder="Search brand or industry…" value={search} onChange={(e) => setSearch(e.target.value)} className="!w-[260px] mb-2" />
      {loading ? <Loading /> : <DataTable rows={(data ?? []).map((b: Row) => ({ ...b, id: b.brand_id }) as Row)} onRowClick={(b) => setSel(b.brand_id)} maxHeight="360px" cols={[
        { key: "n", header: "Brand", render: (b) => <b>{b.brand_name}</b> }, { key: "i", header: "Industry", render: (b) => b.industry },
        { key: "q", header: "Latest qualification", render: (b) => b.qualification_status ? titleCase(b.qualification_status) : "Unknown" }, { key: "s", header: "Source campaign", render: (b) => b.source_campaign_name ?? "—" },
        { key: "c", header: "Contacts", align: "right", render: (b) => b.contacts ?? 0 }, { key: "o", header: "Deals", align: "right", render: (b) => b.opportunities ?? 0 },
      ]} />}
      {sel && <Modal wide title={d ? `${d.brand.brand_name} · ${d.brand.industry}` : "Brand"} onClose={() => setSel(null)}>
        {!d ? <Loading /> : <div className="grid grid-cols-2 gap-5 text-[12.5px]">
          <div className="space-y-3">
            <div><h4 className="font-semibold mb-1">Contacts</h4>{d.contacts.map((c: Row) => <div key={c.contact_id} className="border-b border-[#ECEAE4] py-1">{c.contact_name} <span className="text-stone">· {c.job_title}</span></div>)}</div>
            <div><h4 className="font-semibold mb-1">Qualification history</h4>{d.qualification_history.map((q: Row) => <div key={q.history_id} className="border-b border-[#ECEAE4] py-1"><div className="flex justify-between"><b>{titleCase(q.qualification_status)}</b><span className="text-stone">{fmtDate(q.effective_at)}</span></div><div className="text-stone">{q.reason}</div></div>)}</div>
            <div><h4 className="font-semibold mb-1">Deal state history</h4>{d.opportunity_history.map((h: Row) => <div key={h.history_id} className="border-b border-[#ECEAE4] py-1 flex justify-between"><span>{titleCase(h.stage)} · {lakh(h.proposed_value_inr)} proposed / {lakh(h.confirmed_value_inr)} confirmed</span><span className="text-stone">{fmtDate(h.effective_at)}</span></div>)}</div>
          </div>
          <div><h4 className="font-semibold mb-1">Interactions ({d.interactions.length})</h4><div className="max-h-[440px] overflow-y-auto">{d.interactions.map((i: Row) => <div key={i.interaction_id} className="border-b border-[#ECEAE4] py-1"><div className="flex justify-between"><b>{titleCase(i.event_type)}{i.outcome ? ` · ${i.outcome}` : ""}</b><span className="text-stone">{fmtDate(i.occurred_at)}</span></div><div className="text-stone">{i.campaign_name}</div></div>)}</div></div>
        </div>}
      </Modal>}
    </div>
  );
}

function OppBrowser({ cutoff }: { cutoff: string }) {
  const { data, loading } = useData<Row[]>("/api/historical/opportunities" + qs({ cutoff }));
  if (loading) return <Loading />;
  return <DataTable rows={(data ?? []).map((r: Row) => ({ ...r, id: r.opportunity_id }) as Row)} maxHeight="360px" cols={[
    { key: "b", header: "Brand", render: (o) => <b>{o.brand_name}</b> }, { key: "c", header: "Source campaign", render: (o) => o.originating_campaign_name },
    { key: "t", header: "Type", render: (o) => <Badge tone={o.support_type === "cash" ? "green" : "amber"}>{titleCase(o.support_type)}</Badge> },
    { key: "s", header: "Latest stage", render: (o) => (o.stage ? <StatusBadge value={o.stage === "partner_confirmed" ? "signed" : o.stage} label={titleCase(o.stage)} /> : "Unknown") },
    { key: "p", header: "Proposed", align: "right", render: (o) => rupees(o.proposed_value_inr) }, { key: "v", header: "Confirmed value", align: "right", render: (o) => rupees(o.confirmed_value_inr) },
  ]} />;
}

import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Plus } from "lucide-react";
import { useApp, useData } from "../hooks/useApp";
import { api } from "../services/api";
import { Badge, Button, Card, ErrorBox, Loading, Notice, PageHeader, StatusBadge } from "../components/shared/ui";
import ActiveOnly from "../components/shared/ActiveOnly";
import { Kpi } from "../components/dashboard/Kpi";
import { DataTable } from "../components/shared/DataTable";
import { Modal } from "../components/shared/Modal";
import { Field, FormGrid, Input, Select, Textarea } from "../components/forms/Fields";
import { fmtDate, lakh, pct, rupees, titleCase } from "../utils/format";
import { Row } from "../types";

export default function Finance() {
  const { mode } = useApp();
  if (mode !== "active") return <ActiveOnly title="Finance & Collections" />;
  return <Active />;
}

function Active() {
  const { bump } = useApp();
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") || "payments";
  const { data, loading, error, reload } = useData<Row>("/api/active/finance");
  const [filter, setFilter] = useState("all");
  const [pay, setPay] = useState<Row | null>(null);
  const [form, setForm] = useState<string | null>(null);
  if (loading) return <Loading />; if (error || !data) return <ErrorBox error={error ?? "?"} onRetry={reload} />;
  const s = data.summary;
  const pays: Row[] = data.payments.filter((p: Row) => filter === "all" || (filter === "overdue" && p.overdue) || (filter === "upcoming" && !p.overdue && p.status !== "paid" && !p.due_after_festival) || (filter === "risk" && p.at_risk) || (filter === "verify" && p.status === "pending_verification"));
  const tabs = [["payments", "Payments"], ["commissions", "Aggregator commissions"], ["inkind", "In-kind tracker"]];
  return (
    <div className="space-y-4">
      <PageHeader title="Finance & collections" subtitle="Cash collection is the primary objective. Only VERIFIED receipts before festival opening count as cash." actions={<>
        <Button onClick={() => setForm("schedule")}><Plus size={13} />Schedule payment</Button><Button variant="primary" onClick={() => setForm("receipt")}><Plus size={13} />Record receipt</Button></>} />
      <div className="grid grid-cols-6 gap-3">
        <Kpi label="Signed cash value" value={lakh(s.signed_cash_value)} sub="contract value" /><Kpi emphasis label="Gross verified cash received" value={lakh(s.gross_verified_cash)} />
        <Kpi label="Outstanding signed receivables" value={lakh(s.outstanding_receivables)} sub={`${lakh(s.unscheduled_signed_value)} unscheduled`} /><Kpi label="Overdue scheduled payments" value={lakh(s.overdue_amount)} sub={`${s.overdue_payment_count} payments`} tone={s.overdue_payment_count ? "bad" : undefined} />
        <Kpi label="Expected future collections" value={lakh(data.forecast.expected_remaining)} sub="signed outstanding + pipeline" info="Forecast of additional pre-festival cash; not received." /><Kpi label="Direct campaign expenditure" value={lakh(s.direct_campaign_spend)} />
        <Kpi label="Commission accrued" value={rupees(s.commission_accrued)} sub="on verified agency receipts" /><Kpi label="Commission paid" value={rupees(s.commission_paid)} sub={`${rupees(s.commission_outstanding)} owed`} />
        <Kpi label="Net cash after commissions" value={lakh(s.net_cash_after_commission)} /><Kpi label="Net after commissions & spend" value={lakh(s.net_cash_after_commission_and_spend)} />
        <Kpi label="In-kind committed (not cash)" value={lakh(s.inkind_committed)} /><Kpi label="In-kind realized (not cash)" value={lakh(s.inkind_realized)} />
      </div>
      <Notice tone="grey">{data.rule}</Notice>
      <div className="inline-flex border border-line rounded-md overflow-hidden text-[13px]">{tabs.map(([k, l]) => <button key={k} className={`px-3 py-1.5 ${tab === k ? "bg-forest text-white" : "bg-white"}`} onClick={() => setSp({ tab: k })}>{l}</button>)}</div>

      {tab === "payments" && (
        <Card pad={false} title="Payment schedule" subtitle="Click a payment to view/verify receipts"
          actions={<Select value={filter} onChange={setFilter} className="!w-[190px] !py-1" options={[{ value: "all", label: "All payments" }, { value: "overdue", label: "Overdue" }, { value: "upcoming", label: "Upcoming" }, { value: "risk", label: "At risk of missing festival" }, { value: "verify", label: "Pending verification" }]} />}>
          <DataTable rows={pays} onRowClick={setPay} cols={[
            { key: "id", header: "Payment", render: (p) => p.id }, { key: "s", header: "Sponsor", render: (p) => <div><b>{p.sponsor}</b><div className="text-[11.5px] text-stone">{p.opportunity_id} · {p.campaign}</div></div> },
            { key: "a", header: "Scheduled", align: "right", render: (p) => rupees(p.scheduled_amount) }, { key: "d", header: "Due", render: (p) => <span className={p.overdue ? "text-terracotta font-medium" : p.due_after_festival ? "text-[#8a6420]" : ""}>{fmtDate(p.due_date)}{p.overdue ? ` (${p.days_overdue}d late)` : p.due_after_festival ? " · after festival" : ""}</span> },
            { key: "r", header: "Received", align: "right", render: (p) => rupees(p.received) }, { key: "vr", header: "Verified (counts)", align: "right", render: (p) => rupees(p.verified_received) },
            { key: "rd", header: "Last receipt", render: (p) => fmtDate(p.last_receipt_date) }, { key: "st", header: "Status", render: (p) => <StatusBadge value={p.status} /> },
            { key: "v", header: "Verification", render: (p) => p.verification === "n/a" ? "—" : <Badge tone={p.verification === "verified" ? "green" : "amber"}>{p.verification}</Badge> }, { key: "n", header: "Note", render: (p) => <span className="text-[12px] text-stone">{p.note}</span> },
          ]} />
        </Card>
      )}
      {tab === "commissions" && (
        <Card pad={false} title="Aggregator commissions" subtitle="Calculated on attributable VERIFIED receipts only — never on proposed or signed value. Separate from the ₹1.5L direct budget." actions={<><Button size="sm" onClick={() => setForm("agency")}>Add agency</Button><Button size="sm" variant="primary" onClick={() => setForm("commpay")}>Record commission payment</Button></>}>
          <DataTable rows={data.agencies} cols={[
            { key: "n", header: "Agency", render: (a) => <div><b>{a.name}</b><div className="text-[11.5px] text-stone">{a.id} · onboarded {fmtDate(a.onboarded_date)}</div></div> }, { key: "r", header: "Rate", align: "right", render: (a) => pct(a.rate) },
            { key: "o", header: "Opps", align: "right", render: (a) => a.opportunities }, { key: "sv", header: "Signed value", align: "right", render: (a) => rupees(a.signed_value) },
            { key: "v", header: "Attributable verified receipts", align: "right", render: (a) => rupees(a.attributable_verified) }, { key: "ac", header: "Commission accrued", align: "right", render: (a) => rupees(a.accrued) },
            { key: "p", header: "Paid", align: "right", render: (a) => rupees(a.paid) }, { key: "ow", header: "Owed", align: "right", render: (a) => rupees(a.owed) }, { key: "nc", header: "Net sponsorship cash", align: "right", render: (a) => rupees(a.net_cash) },
            { key: "d", header: "Flags", render: (a) => a.duplicate_attribution_flag ? <Badge tone="terracotta">duplicate attribution</Badge> : a.rate > 0.15 ? <Badge tone="terracotta">commission &gt; 15%</Badge> : <Badge tone="green">ok</Badge> },
          ]} />
        </Card>
      )}
      {tab === "inkind" && <InKind data={data} onAdd={() => setForm("inkind")} />}
      {pay && <PaymentModal id={pay.id} onClose={() => setPay(null)} />}
      {form === "schedule" && <ScheduleForm data={data} onClose={() => setForm(null)} />}
      {form === "receipt" && <QuickReceiptForm data={data} onClose={() => setForm(null)} />}
      {form === "agency" && <AgencyForm onClose={() => setForm(null)} />}
      {form === "commpay" && <CommPayForm data={data} onClose={() => setForm(null)} />}
      {form === "inkind" && <InKindForm data={data} onClose={() => setForm(null)} />}
    </div>
  );
}

function PaymentModal({ id, onClose }: { id: string; onClose: () => void }) {
  const { bump } = useApp();
  const { data } = useData<Row>("/api/active/finance");
  const [f, setF] = useState<Row>({ amount: "", receipt_date: "", reference: "", verified: false }); const [err, setErr] = useState<string | null>(null);
  const p = data?.payments.find((x: Row) => x.id === id);
  if (!p) return <Modal title="Payment" onClose={onClose}><Loading /></Modal>;
  const run = async (fn: () => Promise<any>) => { setErr(null); try { await fn(); bump(); } catch (e: any) { setErr(e.message); } };
  return (
    <Modal wide title={`${p.id} · ${p.sponsor}`} onClose={onClose}>
      <div className="space-y-4">{err && <Notice tone="terracotta">{err}</Notice>}
        <div className="grid grid-cols-4 gap-3 text-[12.5px]"><div><div className="text-stone text-[11px]">Scheduled</div><b>{rupees(p.scheduled_amount)}</b></div><div><div className="text-stone text-[11px]">Due</div>{fmtDate(p.due_date)}</div><div><div className="text-stone text-[11px]">Verified (counts as cash)</div><b>{rupees(p.verified_received)}</b></div><div><div className="text-stone text-[11px]">Status</div><StatusBadge value={p.status} /></div></div>
        <div><h4 className="font-semibold mb-1">Receipts</h4>
          {p.receipts.length ? <table><thead><tr><th>ID</th><th>Date</th><th style={{ textAlign: "right" }}>Amount</th><th>Reference</th><th>Verification</th><th /></tr></thead><tbody>{p.receipts.map((r: Row) => (
            <tr key={r.id} className="row"><td>{r.id}</td><td>{fmtDate(r.receipt_date)}</td><td className="text-right num">{rupees(r.amount)}</td><td className="text-stone">{r.reference}</td><td><Badge tone={r.verified ? "green" : "amber"}>{r.verified ? "verified" : "unverified"}</Badge></td>
              <td className="text-right"><Button size="sm" onClick={() => run(() => api.patch(`/api/active/receipts/${r.id}`, { verified: r.verified ? 0 : 1 }))}>{r.verified ? "Unverify" : "Verify receipt"}</Button> <Button size="sm" variant="danger" onClick={() => run(() => api.del(`/api/active/receipts/${r.id}`))}>Delete</Button></td></tr>))}</tbody></table> : <div className="text-stone text-[12.5px]">No receipts yet.</div>}
        </div>
        <div className="border-t border-line pt-3"><h4 className="font-semibold mb-2">Record receipt (partial or full)</h4>
          <FormGrid><Field label="Amount (₹)" hint={`Outstanding on this line: ${rupees(p.scheduled_amount - p.received)}`}><Input type="number" min={1} value={f.amount} onChange={(e) => setF({ ...f, amount: e.target.value })} /></Field>
            <Field label="Receipt date" hint="Defaults to as-of date; cannot be in the future"><Input type="date" value={f.receipt_date} onChange={(e) => setF({ ...f, receipt_date: e.target.value })} /></Field>
            <Field label="Reference / note"><Input value={f.reference} onChange={(e) => setF({ ...f, reference: e.target.value })} /></Field>
            <Field label="Verification"><label className="flex items-center gap-2 mt-1.5"><input type="checkbox" checked={f.verified} onChange={(e) => setF({ ...f, verified: e.target.checked })} />Verified against bank statement</label></Field></FormGrid>
          <Button className="mt-2" variant="primary" disabled={!f.amount} onClick={() => run(async () => { await api.post("/api/active/receipts", { payment_id: p.id, amount: Number(f.amount), receipt_date: f.receipt_date || null, verified: f.verified ? 1 : 0, reference: f.reference || null }); setF({ amount: "", receipt_date: "", reference: "", verified: false }); })}>Record receipt</Button>
        </div>
      </div>
    </Modal>
  );
}

function ScheduleForm({ data, onClose }: { data: Row; onClose: () => void }) {
  const { bump } = useApp(); const [f, setF] = useState<Row>({}); const [err, setErr] = useState<string | null>(null);
  return (
    <Modal title="Create payment schedule line" onClose={onClose} footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!f.opportunity_id || !f.amount || !f.due_date} onClick={async () => { try { await api.post("/api/active/payments", { opportunity_id: f.opportunity_id, scheduled_amount: Number(f.amount), due_date: f.due_date, note: f.note }); bump(); onClose(); } catch (e: any) { setErr(e.message); } }}>Create</Button></>}>
      <div className="space-y-3">{err && <Notice tone="terracotta">{err}</Notice>}
        <Field label="Signed cash opportunity"><Select value={f.opportunity_id ?? ""} onChange={(v) => setF({ ...f, opportunity_id: v })} placeholder="Select…" options={data.signed_opportunities.map((o: Row) => ({ value: o.id, label: `${o.id} · ${o.label} (outstanding ${lakh(o.outstanding)})` }))} /></Field>
        <FormGrid><Field label="Scheduled amount (₹)"><Input type="number" min={1} value={f.amount ?? ""} onChange={(e) => setF({ ...f, amount: e.target.value })} /></Field><Field label="Due date"><Input type="date" value={f.due_date ?? ""} onChange={(e) => setF({ ...f, due_date: e.target.value })} /></Field></FormGrid>
        <Field label="Note"><Input value={f.note ?? ""} onChange={(e) => setF({ ...f, note: e.target.value })} placeholder="e.g. 30% advance" /></Field>
        <p className="text-[11.5px] text-stone">Scheduled payments are plans, not cash. Total scheduled cannot exceed the signed value.</p>
      </div>
    </Modal>
  );
}
function QuickReceiptForm({ data, onClose }: { data: Row; onClose: () => void }) {
  const { bump } = useApp(); const [f, setF] = useState<Row>({ verified: true }); const [err, setErr] = useState<string | null>(null);
  return (
    <Modal title="Record receipt against a signed opportunity" onClose={onClose} footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!f.opportunity_id || !f.amount} onClick={async () => { try { await api.post("/api/active/receipts/quick", { opportunity_id: f.opportunity_id, amount: Number(f.amount), receipt_date: f.receipt_date || null, verified: f.verified ? 1 : 0, reference: f.reference || null }); bump(); onClose(); } catch (e: any) { setErr(e.message); } }}>Record receipt</Button></>}>
      <div className="space-y-3">{err && <Notice tone="terracotta">{err}</Notice>}
        <Field label="Signed cash opportunity"><Select value={f.opportunity_id ?? ""} onChange={(v) => setF({ ...f, opportunity_id: v })} placeholder="Select…" options={data.signed_opportunities.map((o: Row) => ({ value: o.id, label: `${o.id} · ${o.label} (outstanding ${lakh(o.outstanding)})` }))} /></Field>
        <FormGrid><Field label="Amount received (₹)"><Input type="number" min={1} value={f.amount ?? ""} onChange={(e) => setF({ ...f, amount: e.target.value })} /></Field><Field label="Receipt date" hint="Defaults to as-of date"><Input type="date" value={f.receipt_date ?? ""} onChange={(e) => setF({ ...f, receipt_date: e.target.value })} /></Field></FormGrid>
        <Field label="Reference"><Input value={f.reference ?? ""} onChange={(e) => setF({ ...f, reference: e.target.value })} /></Field>
        <label className="flex items-center gap-2"><input type="checkbox" checked={f.verified} onChange={(e) => setF({ ...f, verified: e.target.checked })} />Verified against bank statement (only verified receipts count as cash)</label>
        <p className="text-[11.5px] text-stone">The amount is allocated to the earliest unsettled payment lines for this opportunity.</p>
      </div>
    </Modal>
  );
}
function AgencyForm({ onClose }: { onClose: () => void }) {
  const { bump } = useApp(); const [f, setF] = useState<Row>({ rate: "12.5" }); const [err, setErr] = useState<string | null>(null);
  return (
    <Modal title="Add aggregator agency" onClose={onClose} footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!f.name} onClick={async () => { try { await api.post("/api/active/agencies", { name: f.name, commission_rate: Number(f.rate) / 100, notes: f.notes }); bump(); onClose(); } catch (e: any) { setErr(e.message); } }}>Add</Button></>}>
      <div className="space-y-3">{err && <Notice tone="terracotta">{err}</Notice>}<FormGrid><Field label="Agency name"><Input value={f.name ?? ""} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field><Field label="Commission rate (%)" hint="Plan range 10–15%"><Input type="number" step="0.5" min={0} max={50} value={f.rate} onChange={(e) => setF({ ...f, rate: e.target.value })} /></Field></FormGrid></div>
    </Modal>
  );
}
function CommPayForm({ data, onClose }: { data: Row; onClose: () => void }) {
  const { bump } = useApp(); const [f, setF] = useState<Row>({}); const [err, setErr] = useState<string | null>(null);
  return (
    <Modal title="Record commission payment" onClose={onClose} footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!f.agency_id || !f.amount} onClick={async () => { try { await api.post("/api/active/commission-payments", { agency_id: f.agency_id, amount: Number(f.amount), paid_date: f.date || null, note: f.note }); bump(); onClose(); } catch (e: any) { setErr(e.message); } }}>Record</Button></>}>
      <div className="space-y-3">{err && <Notice tone="terracotta">{err}</Notice>}
        <FormGrid><Field label="Agency"><Select value={f.agency_id ?? ""} onChange={(v) => setF({ ...f, agency_id: v })} placeholder="Select…" options={data.agencies.map((a: Row) => ({ value: a.id, label: `${a.name} (owed ${rupees(a.owed)})` }))} /></Field><Field label="Amount (₹)"><Input type="number" min={1} value={f.amount ?? ""} onChange={(e) => setF({ ...f, amount: e.target.value })} /></Field><Field label="Paid date"><Input type="date" value={f.date ?? ""} onChange={(e) => setF({ ...f, date: e.target.value })} /></Field></FormGrid></div>
    </Modal>
  );
}

function InKind({ data, onAdd }: { data: Row; onAdd: () => void }) {
  const { bump } = useApp(); const [err, setErr] = useState<string | null>(null);
  const setStatus = async (k: Row, status: string) => { setErr(null); try { await api.patch(`/api/active/inkind/${k.id}`, { status }); bump(); } catch (e: any) { setErr(e.message); } };
  const byExp: Record<string, number> = {}; data.inkind.forEach((k: Row) => { byExp[k.expense_id] = (byExp[k.expense_id] || 0) + k.committed_value; });
  return (
    <div className="space-y-4">{err && <Notice tone="terracotta">{err}</Notice>}
      <Notice tone="amber">In-kind value is <b>cost substitution, never cash revenue</b>. Savings are capped at the planned expense they genuinely replace (retail valuation above that is ignored); unusable commitments count as zero. Committed ≠ realized: only delivered items count as realized.</Notice>
      <Card pad={false} title="In-kind commitments" actions={<Button size="sm" variant="primary" onClick={onAdd}><Plus size={13} />Add commitment</Button>}>
        <DataTable rows={data.inkind} cols={[
          { key: "s", header: "Sponsor", render: (k) => <div><b>{k.sponsor}</b><div className="text-[11.5px] text-stone">{k.id}</div></div> }, { key: "c", header: "Expense category", render: (k) => k.category },
          { key: "p", header: "Planned expense", align: "right", render: (k) => rupees(k.planned_expense) }, { key: "i", header: "Agreed items", render: (k) => <span className="text-[12px]">{k.agreed_items}</span> },
          { key: "v", header: "Validated value", align: "right", render: (k) => rupees(k.validated_value) }, { key: "cm", header: "Committed saving", align: "right", render: (k) => rupees(k.committed_value) },
          { key: "dl", header: "Delivery deadline", render: (k) => <span className={k.deadline_missed ? "text-terracotta font-medium" : k.deadline_soon ? "text-[#8a6420] font-medium" : ""}>{fmtDate(k.delivery_deadline)}{k.days_to_deadline !== null && k.status !== "delivered" ? ` (${k.days_to_deadline}d)` : ""}</span> },
          { key: "st", header: "Delivery status", render: (k) => <select aria-label="Delivery status" value={k.status} onChange={(e) => setStatus(k, e.target.value)} className="border border-line rounded px-1.5 py-1 text-[12.5px] bg-white">{["proposed", "confirmed", "in_transit", "delivered", "failed"].map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</select> },
          { key: "r", header: "Expenditure avoided", align: "right", render: (k) => rupees(k.realized_value) }, { key: "u", header: "Usable", render: (k) => (k.usable ? "Yes" : <Badge tone="terracotta">No</Badge>) },
        ]} />
      </Card>
      <Card pad={false} title="Planned expenses targeted for substitution" subtitle="Coverage = confirmed usable commitments ÷ planned expenses (drives the Day-30 in-kind decision)">
        <DataTable rows={data.planned_expenses.map((p: Row) => ({ ...p, covered: Math.min(byExp[p.id] || 0, p.amount) }))} cols={[
          { key: "c", header: "Category", render: (p) => <b>{p.category}</b> }, { key: "d", header: "Description", render: (p) => p.description }, { key: "a", header: "Planned expenditure", align: "right", render: (p) => rupees(p.amount) },
          { key: "cv", header: "Covered by commitments", align: "right", render: (p) => rupees(p.covered) }, { key: "cp", header: "Coverage", align: "right", render: (p) => pct(p.amount ? p.covered / p.amount : null, 0) },
        ]} />
      </Card>
    </div>
  );
}
function InKindForm({ data, onClose }: { data: Row; onClose: () => void }) {
  const { bump } = useApp(); const [f, setF] = useState<Row>({ status: "proposed" }); const [sp, setSp] = useState<Row[]>([]); const [err, setErr] = useState<string | null>(null);
  useState(() => { api.get("/api/active/sponsors").then(setSp); });
  return (
    <Modal title="Add in-kind commitment" onClose={onClose} footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!f.sponsor_id || !f.expense_id || !f.agreed_items} onClick={async () => { try { await api.post("/api/active/inkind", { sponsor_id: f.sponsor_id, expense_id: f.expense_id, agreed_items: f.agreed_items, validated_value: Number(f.validated_value || 0), delivery_deadline: f.deadline || null, status: f.status, notes: f.notes }); bump(); onClose(); } catch (e: any) { setErr(e.message); } }}>Add</Button></>}>
      <div className="space-y-3">{err && <Notice tone="terracotta">{err}</Notice>}
        <FormGrid><Field label="Sponsor"><Select value={f.sponsor_id ?? ""} onChange={(v) => setF({ ...f, sponsor_id: v })} placeholder="Select…" options={sp.map((s) => ({ value: s.id, label: s.name }))} /></Field>
          <Field label="Planned expense replaced"><Select value={f.expense_id ?? ""} onChange={(v) => setF({ ...f, expense_id: v })} placeholder="Select…" options={data.planned_expenses.map((p: Row) => ({ value: p.id, label: `${p.category} (${rupees(p.amount)})` }))} /></Field>
          <Field label="Validated replacement value (₹)" hint="What the festival genuinely avoids paying"><Input type="number" min={0} value={f.validated_value ?? ""} onChange={(e) => setF({ ...f, validated_value: e.target.value })} /></Field>
          <Field label="Delivery deadline"><Input type="date" value={f.deadline ?? ""} onChange={(e) => setF({ ...f, deadline: e.target.value })} /></Field></FormGrid>
        <Field label="Agreed products or services"><Textarea value={f.agreed_items ?? ""} onChange={(e) => setF({ ...f, agreed_items: e.target.value })} /></Field>
      </div>
    </Modal>
  );
}

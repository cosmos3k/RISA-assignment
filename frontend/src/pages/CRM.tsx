import { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { useApp, useData } from "../hooks/useApp";
import { api, qs } from "../services/api";
import { Badge, Button, Card, ErrorBox, Loading, Notice, PageHeader, Sim, StatusBadge } from "../components/shared/ui";
import { DataTable } from "../components/shared/DataTable";
import { Modal } from "../components/shared/Modal";
import { Field, FormGrid, Input, Select, Textarea } from "../components/forms/Fields";
import TaskModal from "../components/forms/TaskModal";
import { OppModal } from "./Pipeline";
import { fmtDate, lakh, titleCase } from "../utils/format";
import { Row } from "../types";

const INDUSTRIES = ["Banking & FinTech", "Electronics & Technology", "FMCG & Beverages", "Hospitality & Travel", "AI & Software"];
const CLASS_TONE: Record<string, string> = { high: "green", medium: "amber", low: "terracotta", unscored: "grey" };

export default function CRM() {
  const { mode } = useApp();
  return mode === "active" ? <ActiveCRM /> : <HistoricalCRM />;
}

function ActiveCRM() {
  const { team } = useApp();
  const [f, setF] = useState({ search: "", industry: "", owner: "", klass: "" });
  const { data, loading, error, reload } = useData<Row[]>("/api/active/sponsors" + qs(f));
  const [sel, setSel] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  return (
    <div className="space-y-4">
      <PageHeader title="Sponsor CRM" subtitle="Simulated prospects for CampusFest Mumbai. Qualification scores marked sim are placeholders until you score them." actions={<Button variant="primary" onClick={() => setAdding(true)}><Plus size={14} />Add sponsor</Button>} />
      <Card pad={false}>
        <div className="p-3 flex flex-wrap gap-2 border-b border-line">
          <Input placeholder="Search sponsor or industry…" value={f.search} onChange={(e) => setF({ ...f, search: e.target.value })} className="!w-[260px]" />
          <Select value={f.industry} onChange={(v) => setF({ ...f, industry: v })} placeholder="All industries" options={INDUSTRIES.map((i) => ({ value: i, label: i }))} className="!w-[210px]" />
          <Select value={f.owner} onChange={(v) => setF({ ...f, owner: v })} placeholder="All owners" options={team.map((t) => ({ value: t.id, label: t.name }))} className="!w-[160px]" />
          <Select value={f.klass} onChange={(v) => setF({ ...f, klass: v })} placeholder="All priorities" options={[{ value: "high", label: "High (≥75)" }, { value: "medium", label: "Medium (50–74)" }, { value: "low", label: "Low (<50)" }, { value: "unscored", label: "Unscored" }]} className="!w-[160px]" />
          <div className="ml-auto text-[12.5px] text-stone self-center">{data?.length ?? 0} sponsors</div>
        </div>
        {loading ? <Loading /> : error ? <ErrorBox error={error} onRetry={reload} /> : <DataTable rows={data!} onRowClick={(r) => setSel(r.id)} maxHeight="calc(100vh - 290px)" cols={[
          { key: "n", header: "Sponsor", render: (s) => <div><b>{s.name}</b><Sim on={s.simulated} />{s.source_ref && <span className="ml-1.5 text-[11px] text-stone" title="Name reused from the historical workbook; activity here is simulated">ref {s.source_ref}</span>}<div className="text-[11.5px] text-stone">{s.id}</div></div> },
          { key: "i", header: "Industry", render: (s) => s.industry }, { key: "ct", header: "Contacts", render: (s) => s.contacts.map((c: Row) => c.name).join(", ") || "—" },
          { key: "q", header: "Priority score", render: (s) => <span><Badge tone={CLASS_TONE[s.class]}>{s.score !== null ? `${s.score} · ${titleCase(s.class)}` : "Unscored"}</Badge>{s.score !== null && s.scores_simulated ? <Sim /> : null}</span> },
          { key: "src", header: "Source campaign", render: (s) => <span className="text-[12.5px]">{s.campaign ?? "—"}</span> },
          { key: "o", header: "Owner", render: (s) => s.owner }, { key: "op", header: "Opps", align: "right", render: (s) => s.opportunity_count },
          { key: "li", header: "Last contact", render: (s) => fmtDate(s.last_interaction) }, { key: "nf", header: "Next follow-up", render: (s) => fmtDate(s.next_followup) },
        ]} />}
      </Card>
      {sel && <SponsorModal id={sel} onClose={() => setSel(null)} />}
      {adding && <NewSponsor onClose={() => setAdding(false)} />}
    </div>
  );
}

function NewSponsor({ onClose }: { onClose: () => void }) {
  const { team, campaigns, bump } = useApp();
  const [f, setF] = useState<Row>({ pursuit: "cash" }); const [err, setErr] = useState<string | null>(null);
  const set = (k: string) => (v: any) => setF((p) => ({ ...p, [k]: v }));
  const save = async () => { try { await api.post("/api/active/sponsors", { name: f.name, industry: f.industry, pursuit: f.pursuit, owner_id: f.owner_id || null, campaign_id: f.campaign_id || null, notes: f.notes || null }); bump(); onClose(); } catch (e: any) { setErr(e.message); } };
  return (
    <Modal title="Add sponsor" onClose={onClose} footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!f.name} onClick={save}>Add sponsor</Button></>}>
      <div className="space-y-3">{err && <Notice tone="terracotta">{err}</Notice>}
        <FormGrid>
          <Field label="Sponsor name"><Input value={f.name ?? ""} onChange={(e) => set("name")(e.target.value)} autoFocus /></Field>
          <Field label="Industry"><Select value={f.industry ?? ""} onChange={set("industry")} placeholder="Select…" options={INDUSTRIES.map((i) => ({ value: i, label: i }))} /></Field>
          <Field label="Pursuit"><Select value={f.pursuit} onChange={set("pursuit")} options={[{ value: "cash", label: "Cash sponsorship" }, { value: "in_kind", label: "In-kind / barter" }, { value: "both", label: "Both" }]} /></Field>
          <Field label="Acquisition source campaign"><Select value={f.campaign_id ?? ""} onChange={set("campaign_id")} placeholder="— none —" options={campaigns.map((c) => ({ value: c.id, label: c.name }))} /></Field>
          <Field label="Owner"><Select value={f.owner_id ?? ""} onChange={set("owner_id")} placeholder="— unassigned —" options={team.map((t) => ({ value: t.id, label: t.name }))} /></Field>
        </FormGrid>
        <Field label="Notes"><Textarea value={f.notes ?? ""} onChange={(e) => set("notes")(e.target.value)} /></Field>
      </div>
    </Modal>
  );
}

function SponsorModal({ id, onClose }: { id: string; onClose: () => void }) {
  const { team, bump } = useApp();
  const { data, loading, error, reload } = useData<Row>(`/api/active/sponsors/${id}`);
  const { data: cfg } = useData<Row>("/api/config");
  const [scores, setScores] = useState<Row>({});
  const [meta, setMeta] = useState<Row>({});
  const [contact, setContact] = useState<Row | null>(null);
  const [inter, setInter] = useState<Row | null>(null);
  const [task, setTask] = useState<Row | null>(null);
  const [opp, setOpp] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const keys = ["s_alignment", "s_payment_probability", "s_budget_potential", "s_accessibility", "s_feasibility", "s_compliance"];
  useEffect(() => { if (data) { setScores(Object.fromEntries(keys.map((k) => [k, data.sponsor[k]]))); setMeta({ owner_id: data.sponsor.owner_id, next_followup: data.sponsor.next_followup, notes: data.sponsor.notes }); } }, [data?.sponsor?.id, data?.sponsor?.score]);
  if (loading) return <Modal title="Sponsor" onClose={onClose}><Loading /></Modal>;
  if (error || !data) return <Modal title="Sponsor" onClose={onClose}><ErrorBox error={error ?? "?"} /></Modal>;
  const s = data.sponsor, crit = cfg?.qualification.criteria ?? [], cl = cfg?.qualification.classification ?? { high_min: 75, medium_min: 50 };
  const complete = keys.every((k) => scores[k]);
  const live = complete ? crit.reduce((a: number, c: Row, i: number) => a + c.weight * (scores[keys[i]] / 5), 0) * 100 : null;
  const liveClass = live === null ? "unscored" : live >= cl.high_min ? "high" : live >= cl.medium_min ? "medium" : "low";
  const call = async (fn: () => Promise<any>) => { setErr(null); try { await fn(); bump(); reload(); } catch (e: any) { setErr(e.message); } };
  return (
    <Modal wide title={`${s.name} · ${s.industry}`} onClose={onClose}>
      <div className="space-y-4">
        {err && <Notice tone="terracotta">{err}</Notice>}
        <div className="flex gap-2 flex-wrap">
          <Button onClick={() => setOpp(true)}><Plus size={13} />Create opportunity</Button>
          <Button onClick={() => setTask({ title: `Follow up: ${s.name}`, description: `Follow-up with ${s.name}.`, sponsor_id: s.id, campaign_id: s.campaign_id, owner_id: s.owner_id, priority: "medium" })}>Create follow-up task</Button>
          <Button onClick={() => setContact({ sponsor_id: s.id })}>Add contact</Button>
          <Button onClick={() => setInter({ sponsor_id: s.id, type: "call", date: "" })}>Log interaction</Button>
        </div>
        <div className="grid grid-cols-5 gap-5">
          <div className="col-span-3 space-y-4">
            <div>
              <h4 className="font-semibold mb-1.5">Qualification — weighted score <span className="font-normal text-stone">(1–5 per criterion → score out of 100)</span></h4>
              {s.scores_simulated && s.score !== null ? <Notice tone="grey">These scores are <b>simulated placeholders</b>. Saving your own scores replaces them.</Notice> : null}
              <div className="mt-2 space-y-1.5">
                {crit.map((c: Row, i: number) => (
                  <div key={c.key} className="flex items-center gap-3">
                    <div className="w-[230px] text-[12.5px]">{c.label} <span className="text-stone">({Math.round(c.weight * 100)}%)</span></div>
                    <div className="flex gap-1">{[1, 2, 3, 4, 5].map((n) => <button key={n} onClick={() => setScores({ ...scores, [keys[i]]: n })} className={`w-7 h-7 rounded border text-[12.5px] ${scores[keys[i]] === n ? "bg-forest text-white border-forest" : "bg-white border-line hover:bg-paper"}`} aria-label={`${c.label} ${n}`}>{n}</button>)}</div>
                  </div>
                ))}
              </div>
              <div className="mt-2 flex items-center gap-3">
                <div className="text-[13px]">Score: <b className="num text-[16px]">{live === null ? "—" : live.toFixed(1)}</b> <Badge tone={CLASS_TONE[liveClass]}>{titleCase(liveClass)} priority</Badge></div>
                <Button size="sm" variant="primary" disabled={!complete} onClick={() => call(() => api.patch(`/api/active/sponsors/${id}`, scores))}>Save qualification</Button>
                <span className="text-[11.5px] text-stone">High ≥ {cl.high_min} · Medium ≥ {cl.medium_min} (planning assumption)</span>
              </div>
            </div>
            <div>
              <h4 className="font-semibold mb-1.5">Details</h4>
              <FormGrid>
                <Field label="Owner"><Select value={meta.owner_id ?? ""} onChange={(v) => setMeta({ ...meta, owner_id: v })} placeholder="—" options={team.map((t) => ({ value: t.id, label: t.name }))} /></Field>
                <Field label="Next follow-up"><Input type="date" value={meta.next_followup ?? ""} onChange={(e) => setMeta({ ...meta, next_followup: e.target.value })} /></Field>
              </FormGrid>
              <Field label="Notes" className="mt-2"><Textarea value={meta.notes ?? ""} onChange={(e) => setMeta({ ...meta, notes: e.target.value })} /></Field>
              <Button size="sm" className="mt-2" onClick={() => call(() => api.patch(`/api/active/sponsors/${id}`, { owner_id: meta.owner_id || null, next_followup: meta.next_followup || null, notes: meta.notes }))}>Save details</Button>
            </div>
          </div>
          <div className="col-span-2 space-y-4 text-[12.5px]">
            <div><h4 className="font-semibold mb-1">Contacts</h4>{s.contacts.length ? s.contacts.map((c: Row) => <div key={c.id} className="border-b border-[#ECEAE4] py-1">{c.name}<div className="text-stone">{c.title}</div></div>) : <span className="text-stone">No contacts yet.</span>}</div>
            <div><h4 className="font-semibold mb-1">Opportunities</h4>{data.opportunities.length ? data.opportunities.map((o: Row) => <div key={o.id} className="border-b border-[#ECEAE4] py-1 flex justify-between"><span>{o.id} · {o.campaign}</span><StatusBadge value={o.stage} /></div>) : <span className="text-stone">None yet.</span>}</div>
            <div><h4 className="font-semibold mb-1">Interaction history</h4><div className="max-h-[220px] overflow-y-auto">{data.interactions.length ? data.interactions.map((i: Row) => <div key={i.id} className="border-b border-[#ECEAE4] py-1"><div className="flex justify-between"><b>{titleCase(i.type)}</b><span className="text-stone">{fmtDate(i.date)}</span></div><div className="text-stone">{i.summary}</div></div>) : <span className="text-stone">No interactions logged.</span>}</div></div>
          </div>
        </div>
      </div>
      {contact && <ContactForm init={contact} onClose={() => setContact(null)} onSaved={() => { setContact(null); bump(); reload(); }} />}
      {inter && <InteractionForm init={inter} onClose={() => setInter(null)} onSaved={() => { setInter(null); bump(); reload(); }} />}
      {task && <TaskModal initial={task} onClose={() => setTask(null)} onSaved={reload} />}
      {opp && <OppModal opp={null} preset={{ sponsor_id: s.id, campaign_id: s.campaign_id, owner_id: s.owner_id }} onClose={() => { setOpp(false); reload(); }} />}
    </Modal>
  );
}

function ContactForm({ init, onClose, onSaved }: { init: Row; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState<Row>(init); const [err, setErr] = useState<string | null>(null);
  return (
    <Modal title="Add contact" onClose={onClose} footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!f.name} onClick={async () => { try { await api.post("/api/active/contacts", { sponsor_id: f.sponsor_id, name: f.name, title: f.title, email: f.email }); onSaved(); } catch (e: any) { setErr(e.message); } }}>Add</Button></>}>
      <div className="space-y-3">{err && <Notice tone="terracotta">{err}</Notice>}
        <FormGrid><Field label="Name"><Input value={f.name ?? ""} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field><Field label="Job title"><Input value={f.title ?? ""} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field></FormGrid>
      </div>
    </Modal>
  );
}
function InteractionForm({ init, onClose, onSaved }: { init: Row; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState<Row>(init); const [err, setErr] = useState<string | null>(null);
  return (
    <Modal title="Log interaction" onClose={onClose} footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" onClick={async () => { try { await api.post("/api/active/interactions", { sponsor_id: f.sponsor_id, type: f.type, date: f.date || null, summary: f.summary, outcome: f.outcome }); onSaved(); } catch (e: any) { setErr(e.message); } }}>Log</Button></>}>
      <div className="space-y-3">{err && <Notice tone="terracotta">{err}</Notice>}
        <FormGrid>
          <Field label="Type"><Select value={f.type} onChange={(v) => setF({ ...f, type: v })} options={["call", "email", "meeting", "note", "introduction", "enquiry"].map((t) => ({ value: t, label: titleCase(t) }))} /></Field>
          <Field label="Date" hint="Defaults to the as-of date"><Input type="date" value={f.date ?? ""} onChange={(e) => setF({ ...f, date: e.target.value })} /></Field>
        </FormGrid>
        <Field label="Summary"><Textarea value={f.summary ?? ""} onChange={(e) => setF({ ...f, summary: e.target.value })} /></Field>
      </div>
    </Modal>
  );
}

function HistoricalCRM() {
  const { hCutoff } = useApp();
  const [search, setSearch] = useState("");
  const { data, loading, error, reload } = useData<Row[]>("/api/historical/brands" + qs({ search, cutoff: hCutoff }));
  const [sel, setSel] = useState<string | null>(null);
  const { data: d } = useData<Row>(sel ? `/api/historical/brands/${sel}` + qs({ cutoff: hCutoff }) : null);
  return (
    <div className="space-y-4">
      <PageHeader title="Historical sponsor CRM — CampusFest 2025" subtitle="Brands, contacts and history from the original workbook. Read-only; latest qualification per brand at the cutoff." />
      <Card pad={false}>
        <div className="p-3 border-b border-line flex gap-2"><Input placeholder="Search brand, industry or ID…" value={search} onChange={(e) => setSearch(e.target.value)} className="!w-[280px]" /><div className="ml-auto text-[12.5px] text-stone self-center">{data?.length ?? 0} brands</div></div>
        {loading ? <Loading /> : error ? <ErrorBox error={error} onRetry={reload} /> : <DataTable rows={(data ?? []).map((b: Row) => ({ ...b, id: b.brand_id }) as Row)} onRowClick={(b) => setSel(b.brand_id)} maxHeight="calc(100vh - 280px)" cols={[
          { key: "n", header: "Brand", render: (b) => <div><b>{b.brand_name}</b><div className="text-[11.5px] text-stone">{b.brand_id}</div></div> }, { key: "i", header: "Industry", render: (b) => b.industry },
          { key: "q", header: "Qualification", render: (b) => b.qualification_status ? <StatusBadge value={b.qualification_status === "qualified" ? "signed" : b.qualification_status === "unqualified" ? "lost" : b.qualification_status === "engaged" ? "negotiating" : "scheduled"} label={titleCase(b.qualification_status)} /> : "Unknown" },
          { key: "s", header: "Acquisition source", render: (b) => b.source_campaign_name ?? "—" }, { key: "c", header: "Contacts", align: "right", render: (b) => b.contacts ?? 0 },
          { key: "it", header: "Interactions", align: "right", render: (b) => b.interactions ?? 0 }, { key: "o", header: "Opps", align: "right", render: (b) => b.opportunities ?? 0 }, { key: "ow", header: "Owner", render: (b) => b.owner_name },
        ]} />}
      </Card>
      {sel && <Modal wide title={d ? `${d.brand.brand_name} · ${d.brand.industry}` : "Brand"} onClose={() => setSel(null)}>
        {!d ? <Loading /> : <div className="grid grid-cols-2 gap-5 text-[12.5px]">
          <div className="space-y-3">
            <div><h4 className="font-semibold mb-1">Contacts</h4>{d.contacts.map((c: Row) => <div key={c.contact_id} className="border-b border-[#ECEAE4] py-1">{c.contact_name} <span className="text-stone">· {c.job_title}</span></div>)}</div>
            <div><h4 className="font-semibold mb-1">Qualification history</h4>{d.qualification_history.map((q: Row) => <div key={q.history_id} className="border-b border-[#ECEAE4] py-1"><div className="flex justify-between"><b>{titleCase(q.qualification_status)}</b><span className="text-stone">{fmtDate(q.effective_at)}</span></div><div className="text-stone">{q.reason}</div></div>)}</div>
            <div><h4 className="font-semibold mb-1">Opportunities</h4>{d.opportunities.length ? d.opportunities.map((o: Row) => <div key={o.opportunity_id} className="border-b border-[#ECEAE4] py-1">{o.opportunity_name} <Badge>{titleCase(o.support_type)}</Badge></div>) : <span className="text-stone">None.</span>}</div>
            <div><h4 className="font-semibold mb-1">Opportunity state history</h4>{d.opportunity_history.map((h: Row) => <div key={h.history_id} className="border-b border-[#ECEAE4] py-1 flex justify-between"><span>{titleCase(h.stage)} · {lakh(h.proposed_value_inr)} proposed / {lakh(h.confirmed_value_inr)} confirmed</span><span className="text-stone">{fmtDate(h.effective_at)}</span></div>)}</div>
          </div>
          <div><h4 className="font-semibold mb-1">Interactions ({d.interactions.length})</h4><div className="max-h-[480px] overflow-y-auto">{d.interactions.map((i: Row) => <div key={i.interaction_id} className="border-b border-[#ECEAE4] py-1"><div className="flex justify-between"><b>{titleCase(i.event_type)}{i.outcome ? ` · ${i.outcome}` : ""}</b><span className="text-stone">{fmtDate(i.occurred_at)}</span></div><div className="text-stone">{i.campaign_name} · {i.contact_name}</div></div>)}</div></div>
        </div>}
      </Modal>}
    </div>
  );
}

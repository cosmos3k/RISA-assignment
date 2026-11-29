import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Plus, Pencil } from "lucide-react";
import { useApp, useData } from "../hooks/useApp";
import { api, qs } from "../services/api";
import { Badge, Button, Card, Disclosure, ErrorBox, Loading, Notice, PageHeader, Sim, StatusBadge, Tabs } from "../components/shared/ui";
import { DataTable } from "../components/shared/DataTable";
import { Drawer, Modal } from "../components/shared/Modal";
import { Field, FormGrid, Input, Select, Textarea } from "../components/forms/Fields";
import { OppModal } from "../components/forms/OppModal";
import TaskModal from "../components/forms/TaskModal";
import { STAGES, Row } from "../types";
import { fmtDate, lakh, rupees, titleCase } from "../utils/format";

const INDUSTRIES = ["Banking & FinTech", "Electronics & Technology", "FMCG & Beverages", "Hospitality & Travel", "AI & Software"];
const CLASS_TONE: Record<string, string> = { high: "green", medium: "amber", low: "terracotta", unscored: "grey" };
const stageLabel = (k: string) => STAGES.find((s) => s.key === k)?.label ?? k;

export default function Sponsors() {
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") === "directory" ? "directory" : "pipeline";
  const [sponsor, setSponsor] = useState<string | null>(null);
  const [newOpp, setNewOpp] = useState(false);
  const [newSp, setNewSp] = useState(false);
  const openOpp = sp.get("open");
  useEffect(() => {
    if (openOpp) api.get(`/api/active/opportunities/${openOpp}`).then((d) => setSponsor(d.opportunity.sponsor_id)).catch(() => {}).finally(() => setSp({}, { replace: true }));
  }, [openOpp]);
  return (
    <div className="space-y-4 max-w-[1280px]">
      <PageHeader title="Which sponsors should we prioritize?" subtitle="Every sponsor and deal in the campaign. Click a row for contacts, score, deal and payment details."
        actions={<><Button onClick={() => setNewSp(true)}><Plus size={14} />Add sponsor</Button><Button variant="primary" onClick={() => setNewOpp(true)}><Plus size={14} />New deal</Button></>} />
      <Tabs value={tab} onChange={(k) => setSp(k === "directory" ? { tab: k } : {})} tabs={[{ key: "pipeline", label: "Sponsor Pipeline" }, { key: "directory", label: "Sponsor Directory" }]} />
      {tab === "pipeline" ? <Pipeline onOpen={setSponsor} /> : <Directory onOpen={setSponsor} />}
      {sponsor && <SponsorDrawer id={sponsor} onClose={() => setSponsor(null)} />}
      {newOpp && <OppModal opp={null} onClose={() => setNewOpp(false)} />}
      {newSp && <NewSponsor onClose={() => setNewSp(false)} />}
    </div>
  );
}

function Pipeline({ onOpen }: { onOpen: (id: string) => void }) {
  const { team, campaigns, bump } = useApp();
  const [f, setF] = useState({ search: "", stage: "", campaign_id: "", owner_id: "" });
  const { data, loading, error, reload } = useData<Row[]>("/api/active/opportunities" + qs(f));
  const [err, setErr] = useState<string | null>(null);
  const [signing, setSigning] = useState<Row | null>(null);
  const setStage = async (o: Row, stage: string) => {
    setErr(null);
    if (stage === "signed" && !(o.signed_value || o.proposed_value)) { setSigning(o); return; }
    try { await api.post(`/api/active/opportunities/${o.id}/stage`, { stage }); bump(); } catch (e: any) { setErr(e.message); }
  };
  const open = (data ?? []).filter((o) => !["lost", "withdrawn", "signed"].includes(o.stage) && o.support_type === "cash");
  return (
    <Card pad={false}>
      <div className="p-3 flex flex-wrap gap-2 items-center border-b border-line">
        <Input placeholder="Search sponsor…" value={f.search} onChange={(e) => setF({ ...f, search: e.target.value })} className="!w-[220px]" />
        <Select value={f.stage} onChange={(v) => setF({ ...f, stage: v })} placeholder="All stages" options={STAGES.map((s) => ({ value: s.key, label: s.label }))} className="!w-[190px]" />
        <Select value={f.campaign_id} onChange={(v) => setF({ ...f, campaign_id: v })} placeholder="All growth strategies" options={campaigns.map((c) => ({ value: c.id, label: c.name }))} className="!w-[250px]" />
        <Select value={f.owner_id} onChange={(v) => setF({ ...f, owner_id: v })} placeholder="All owners" options={team.map((t) => ({ value: t.id, label: t.name }))} className="!w-[160px]" />
        <div className="ml-auto text-[12.5px] text-stone">{data?.length ?? 0} deals · {open.length} open cash deals worth {lakh(open.reduce((a, o) => a + (o.proposed_value || 0), 0))}</div>
      </div>
      {err && <div className="p-3"><Notice tone="terracotta">{err}</Notice></div>}
      {loading ? <Loading /> : error ? <div className="p-3"><ErrorBox error={error} onRetry={reload} /></div> : (
        <DataTable rows={data!} onRowClick={(o) => onOpen(o.sponsor_id)} maxHeight="calc(100vh - 300px)" empty="No deals match these filters." cols={[
          { key: "s", header: "Sponsor", render: (o) => <div><b>{o.sponsor}</b><div className="text-[11.5px] text-stone">{o.industry}</div></div> },
          { key: "st", header: "Stage", render: (o) => (
            <select aria-label="Change stage" value={o.stage} onClick={(e) => e.stopPropagation()} onChange={(e) => setStage(o, e.target.value)} className="border border-line rounded px-1.5 py-1 text-[12.5px] bg-white">
              {STAGES.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}
            </select>) },
          { key: "v", header: "Deal value", align: "right", render: (o) => o.support_type === "in_kind" ? <span className="text-stone">{rupees(o.proposed_value)} <Badge tone="amber">in-kind</Badge></span> : rupees(o.stage === "signed" ? o.signed_value : o.proposed_value) },
          { key: "c", header: "Growth strategy", render: (o) => <span className="text-[12.5px]">{o.campaign}{(o.agency || o.talent) && <span className="block text-[11px] text-stone">via {o.agency || o.talent}</span>}</span> },
          { key: "o", header: "Owner", render: (o) => o.owner },
          { key: "n", header: "Next action", render: (o) => ["signed", "lost", "withdrawn"].includes(o.stage) ? <span className="text-stone">—</span> : o.next_action ? <span className="text-[12.5px]">{o.next_action}{o.stalled && <span className="block text-[11px] text-terracotta">stuck {o.stage_age_days} days in this stage</span>}</span> : <span className="text-terracotta text-[12px]">missing</span> },
        ]} />
      )}
      {signing && <OppModal opp={{ ...signing, stage: "signed" }} onClose={() => setSigning(null)} />}
    </Card>
  );
}

function Directory({ onOpen }: { onOpen: (id: string) => void }) {
  const { team } = useApp();
  const [f, setF] = useState({ search: "", industry: "", owner: "", klass: "" });
  const { data, loading, error, reload } = useData<Row[]>("/api/active/sponsors" + qs(f));
  return (
    <Card pad={false}>
      <div className="p-3 flex flex-wrap gap-2 items-center border-b border-line">
        <Input placeholder="Search sponsor or industry…" value={f.search} onChange={(e) => setF({ ...f, search: e.target.value })} className="!w-[240px]" />
        <Select value={f.industry} onChange={(v) => setF({ ...f, industry: v })} placeholder="All industries" options={INDUSTRIES.map((i) => ({ value: i, label: i }))} className="!w-[210px]" />
        <Select value={f.klass} onChange={(v) => setF({ ...f, klass: v })} placeholder="All priorities" options={[{ value: "high", label: "High priority (≥75)" }, { value: "medium", label: "Medium (50–74)" }, { value: "low", label: "Low (<50)" }, { value: "unscored", label: "Not scored" }]} className="!w-[180px]" />
        <Select value={f.owner} onChange={(v) => setF({ ...f, owner: v })} placeholder="All owners" options={team.map((t) => ({ value: t.id, label: t.name }))} className="!w-[160px]" />
        <div className="ml-auto text-[12.5px] text-stone">{data?.length ?? 0} sponsors</div>
      </div>
      {loading ? <Loading /> : error ? <div className="p-3"><ErrorBox error={error} onRetry={reload} /></div> : (
        <DataTable rows={data!} onRowClick={(s) => onOpen(s.id)} maxHeight="calc(100vh - 300px)" cols={[
          { key: "n", header: "Sponsor", render: (s) => <div><b>{s.name}</b><Sim on={s.simulated} /><div className="text-[11.5px] text-stone">{s.industry}</div></div> },
          { key: "q", header: "Priority score", render: (s) => <Badge tone={CLASS_TONE[s.class]} title={s.scores_simulated ? "Placeholder score (simulated) until you score this sponsor" : "Scored by the team"}>{s.score !== null ? `${s.score} / 100 · ${titleCase(s.class)}` : "Not scored"}{s.score !== null && s.scores_simulated ? " *" : ""}</Badge> },
          { key: "ct", header: "Main contact", render: (s) => s.contacts[0] ? <span>{s.contacts[0].name}<span className="block text-[11px] text-stone">{s.contacts[0].title}</span></span> : "—" },
          { key: "src", header: "Growth strategy", render: (s) => <span className="text-[12.5px]">{s.campaign ?? "—"}</span> },
          { key: "o", header: "Owner", render: (s) => s.owner }, { key: "op", header: "Deals", align: "right", render: (s) => s.opportunity_count },
          { key: "nf", header: "Next follow-up", render: (s) => fmtDate(s.next_followup) },
        ]} />
      )}
      <div className="px-3 py-2 text-[11.5px] text-stone border-t border-line">* Placeholder score in the simulated data — open the sponsor and score it to replace it.</div>
    </Card>
  );
}

function SponsorDrawer({ id, onClose }: { id: string; onClose: () => void }) {
  const { team, bump } = useApp();
  const { data, loading, error, reload } = useData<Row>(`/api/active/sponsors/${id}`);
  const { data: cfg } = useData<Row>("/api/config");
  const [scores, setScores] = useState<Row>({});
  const [meta, setMeta] = useState<Row>({});
  const [editOpp, setEditOpp] = useState<Row | "new" | null>(null);
  const [form, setForm] = useState<string | null>(null);
  const [task, setTask] = useState<Row | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const keys = ["s_alignment", "s_payment_probability", "s_budget_potential", "s_accessibility", "s_feasibility", "s_compliance"];
  useEffect(() => { if (data) { setScores(Object.fromEntries(keys.map((k) => [k, data.sponsor[k]]))); setMeta({ owner_id: data.sponsor.owner_id, next_followup: data.sponsor.next_followup, notes: data.sponsor.notes }); } }, [data?.sponsor?.id, data?.sponsor?.score]);
  if (loading) return <Drawer title="Sponsor" onClose={onClose}><Loading /></Drawer>;
  if (error || !data) return <Drawer title="Sponsor" onClose={onClose}><ErrorBox error={error ?? "Not found"} onRetry={reload} /></Drawer>;
  const s = data.sponsor, crit = cfg?.qualification.criteria ?? [], cl = cfg?.qualification.classification ?? { high_min: 75, medium_min: 50 };
  const complete = keys.every((k) => scores[k]);
  const live = complete ? crit.reduce((a: number, c: Row, i: number) => a + c.weight * (scores[keys[i]] / 5), 0) * 100 : null;
  const liveClass = live === null ? "unscored" : live >= cl.high_min ? "high" : live >= cl.medium_min ? "medium" : "low";
  const call = async (fn: () => Promise<any>) => { setErr(null); try { await fn(); bump(); reload(); } catch (e: any) { setErr(e.message); } };
  return (
    <Drawer title={s.name} subtitle={<>{s.industry} · owner {s.owner ?? "unassigned"} · strategy: {s.campaign ?? "—"} <Sim on={s.simulated} /></>} onClose={onClose}>
      {err && <Notice tone="terracotta">{err}</Notice>}
      <div className="grid grid-cols-3 gap-3">
        <div className="border border-line rounded-md p-3"><div className="text-[11.5px] text-stone">Priority score</div><div className="text-[20px] font-semibold num">{s.score ?? "—"}<span className="text-[13px] text-stone"> / 100</span></div><Badge tone={CLASS_TONE[s.class]}>{titleCase(s.class)}{s.scores_simulated && s.score !== null ? " (placeholder)" : ""}</Badge></div>
        <div className="border border-line rounded-md p-3"><div className="text-[11.5px] text-stone">Main contact</div>{s.contacts.length ? s.contacts.map((c: Row) => <div key={c.id} className="text-[12.5px]"><b>{c.name}</b> · {c.title}{c.email && <div className="text-stone">{c.email}</div>}</div>) : <div className="text-stone text-[12.5px]">No contacts yet</div>}</div>
        <div className="border border-line rounded-md p-3"><div className="text-[11.5px] text-stone">Next follow-up</div><div className="font-semibold">{fmtDate(s.next_followup)}</div><div className="text-[12px] text-stone">last contact {fmtDate(s.last_interaction)}</div></div>
      </div>
      <div className="flex gap-2 flex-wrap">
        <Button size="sm" variant="primary" onClick={() => setTask({ title: `Follow up with ${s.name}`, description: `Follow-up with ${s.name}.`, sponsor_id: s.id, campaign_id: s.campaign_id, owner_id: s.owner_id, priority: "medium" })}>Create follow-up task</Button>
        <Button size="sm" onClick={() => setEditOpp("new")}><Plus size={13} />New deal</Button>
        <Button size="sm" onClick={() => setForm("contact")}>Add contact</Button>
        <Button size="sm" onClick={() => setForm("interaction")}>Log interaction</Button>
      </div>

      <section><h4 className="font-semibold mb-1.5">Deals</h4>
        {data.opportunities.length ? data.opportunities.map((o: Row) => (
          <div key={o.id} className="border border-line rounded-md p-3 mb-2 text-[12.5px]">
            <div className="flex items-center justify-between gap-2"><div><b>{o.campaign}</b> · {titleCase(o.package)} <span className="text-stone">({o.id})</span></div><div className="flex items-center gap-2"><StatusBadge value={o.stage} label={stageLabel(o.stage)} /><Button size="sm" onClick={() => setEditOpp(o)}><Pencil size={12} />Edit deal</Button></div></div>
            <div className="grid grid-cols-4 gap-2 mt-2">
              <div><div className="text-[11px] text-stone">{o.support_type === "in_kind" ? "In-kind value (not cash)" : o.stage === "signed" ? "Signed value" : "Expected value"}</div><b className="num">{rupees(o.stage === "signed" ? o.signed_value || o.proposed_value : o.proposed_value)}</b></div>
              <div><div className="text-[11px] text-stone">Days in this stage</div><span className={o.stalled ? "text-terracotta font-semibold" : ""}>{o.stage_age_days ?? "—"}{o.stalled && " (stalled)"}</span></div>
              <div><div className="text-[11px] text-stone">Expected close</div>{fmtDate(o.expected_close)}</div>
              <div><div className="text-[11px] text-stone">Next action</div>{o.next_action ?? "—"}</div>
            </div>
          </div>)) : <div className="text-stone text-[12.5px]">No deals yet.</div>}
      </section>

      <section><h4 className="font-semibold mb-1.5">Payment expectations</h4>
        {data.payments.length ? <table><thead><tr><th>Due</th><th style={{ textAlign: "right" }}>Scheduled</th><th style={{ textAlign: "right" }}>Verified received</th><th>Status</th></tr></thead><tbody>
          {data.payments.map((p: Row) => <tr key={p.id} className="row"><td>{fmtDate(p.due_date)}{p.due_after_festival && <span className="text-[11px] text-[#8a6420]"> after festival</span>}</td><td className="text-right num">{rupees(p.scheduled_amount)}</td><td className="text-right num">{rupees(p.verified_received)}</td><td><StatusBadge value={p.status} /></td></tr>)}
        </tbody></table> : <div className="text-stone text-[12.5px]">No payments scheduled. Payments are scheduled in Revenue once a cash deal is signed.</div>}
      </section>

      <section><h4 className="font-semibold mb-1.5">Interaction history</h4>
        <div className="max-h-[220px] overflow-y-auto text-[12.5px]">{data.interactions.length ? data.interactions.map((i: Row) => <div key={i.id} className="border-b border-[#ECEAE4] py-1.5"><div className="flex justify-between"><b>{titleCase(i.type)}</b><span className="text-stone">{fmtDate(i.date)}</span></div><div className="text-stone">{i.summary}</div></div>) : <span className="text-stone">No interactions logged.</span>}</div>
      </section>

      {data.tasks.length > 0 && <section><h4 className="font-semibold mb-1.5">Follow-up tasks</h4>{data.tasks.map((t: Row) => <div key={t.id} className="flex justify-between text-[12.5px] border-b border-[#ECEAE4] py-1"><span>{t.title}</span><span><StatusBadge value={t.status} /> <span className="text-stone">{fmtDate(t.due_date)}</span></span></div>)}</section>}

      <Disclosure title="Qualification scoring" hint="six weighted criteria, 1–5 each → score out of 100">
        {s.scores_simulated && s.score !== null ? <Notice tone="grey">The current scores are <b>simulated placeholders</b>. Saving your own scores replaces them.</Notice> : null}
        <div className="mt-2 space-y-1.5">
          {crit.map((c: Row, i: number) => (
            <div key={c.key} className="flex items-center gap-3">
              <div className="w-[240px] text-[12.5px]">{c.label} <span className="text-stone">({Math.round(c.weight * 100)}%)</span></div>
              <div className="flex gap-1">{[1, 2, 3, 4, 5].map((n) => <button key={n} onClick={() => setScores({ ...scores, [keys[i]]: n })} className={`w-7 h-7 rounded border text-[12.5px] ${scores[keys[i]] === n ? "bg-forest text-white border-forest" : "bg-white border-line hover:bg-paper"}`} aria-label={`${c.label} ${n}`}>{n}</button>)}</div>
            </div>))}
        </div>
        <div className="mt-2 flex items-center gap-3 flex-wrap">
          <div>Score: <b className="num text-[16px]">{live === null ? "—" : live.toFixed(1)}</b> <Badge tone={CLASS_TONE[liveClass]}>{titleCase(liveClass)} priority</Badge></div>
          <Button size="sm" variant="primary" disabled={!complete} onClick={() => call(() => api.patch(`/api/active/sponsors/${id}`, scores))}>Save score</Button>
          <span className="text-[11.5px] text-stone">High ≥ {cl.high_min}, Medium ≥ {cl.medium_min} (planning assumption)</span>
        </div>
      </Disclosure>

      <Disclosure title="Sponsor details" hint="owner, follow-up date, notes">
        <FormGrid>
          <Field label="Owner"><Select value={meta.owner_id ?? ""} onChange={(v) => setMeta({ ...meta, owner_id: v })} placeholder="—" options={team.map((t) => ({ value: t.id, label: t.name }))} /></Field>
          <Field label="Next follow-up"><Input type="date" value={meta.next_followup ?? ""} onChange={(e) => setMeta({ ...meta, next_followup: e.target.value })} /></Field>
        </FormGrid>
        <Field label="Notes" className="mt-2"><Textarea value={meta.notes ?? ""} onChange={(e) => setMeta({ ...meta, notes: e.target.value })} /></Field>
        <Button size="sm" className="mt-2" onClick={() => call(() => api.patch(`/api/active/sponsors/${id}`, { owner_id: meta.owner_id || null, next_followup: meta.next_followup || null, notes: meta.notes }))}>Save details</Button>
      </Disclosure>

      {editOpp && <OppModal opp={editOpp === "new" ? null : editOpp} preset={{ sponsor_id: s.id, campaign_id: s.campaign_id, owner_id: s.owner_id }} onClose={() => { setEditOpp(null); reload(); }} />}
      {form === "contact" && <ContactForm sponsorId={s.id} onClose={() => setForm(null)} onSaved={() => { setForm(null); bump(); reload(); }} />}
      {form === "interaction" && <InteractionForm sponsorId={s.id} onClose={() => setForm(null)} onSaved={() => { setForm(null); bump(); reload(); }} />}
      {task && <TaskModal initial={task} onClose={() => setTask(null)} onSaved={reload} />}
    </Drawer>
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
          <Field label="Sponsorship type"><Select value={f.pursuit} onChange={set("pursuit")} options={[{ value: "cash", label: "Cash sponsorship" }, { value: "in_kind", label: "In-kind / barter" }, { value: "both", label: "Both" }]} /></Field>
          <Field label="Growth strategy (source)"><Select value={f.campaign_id ?? ""} onChange={set("campaign_id")} placeholder="— none —" options={campaigns.map((c) => ({ value: c.id, label: c.name }))} /></Field>
          <Field label="Owner"><Select value={f.owner_id ?? ""} onChange={set("owner_id")} placeholder="— unassigned —" options={team.map((t) => ({ value: t.id, label: t.name }))} /></Field>
        </FormGrid>
        <Field label="Notes"><Textarea value={f.notes ?? ""} onChange={(e) => set("notes")(e.target.value)} /></Field>
      </div>
    </Modal>
  );
}
function ContactForm({ sponsorId, onClose, onSaved }: { sponsorId: string; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState<Row>({}); const [err, setErr] = useState<string | null>(null);
  return (
    <Modal title="Add contact" onClose={onClose} footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!f.name} onClick={async () => { try { await api.post("/api/active/contacts", { sponsor_id: sponsorId, name: f.name, title: f.title, email: f.email }); onSaved(); } catch (e: any) { setErr(e.message); } }}>Add</Button></>}>
      <div className="space-y-3">{err && <Notice tone="terracotta">{err}</Notice>}
        <FormGrid><Field label="Name"><Input value={f.name ?? ""} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field><Field label="Job title"><Input value={f.title ?? ""} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field><Field label="Email (optional)"><Input value={f.email ?? ""} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field></FormGrid>
      </div>
    </Modal>
  );
}
function InteractionForm({ sponsorId, onClose, onSaved }: { sponsorId: string; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState<Row>({ type: "call" }); const [err, setErr] = useState<string | null>(null);
  return (
    <Modal title="Log interaction" onClose={onClose} footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" onClick={async () => { try { await api.post("/api/active/interactions", { sponsor_id: sponsorId, type: f.type, date: f.date || null, summary: f.summary, outcome: "logged" }); onSaved(); } catch (e: any) { setErr(e.message); } }}>Log</Button></>}>
      <div className="space-y-3">{err && <Notice tone="terracotta">{err}</Notice>}
        <FormGrid>
          <Field label="Type"><Select value={f.type} onChange={(v) => setF({ ...f, type: v })} options={["call", "email", "meeting", "note"].map((t) => ({ value: t, label: titleCase(t) }))} /></Field>
          <Field label="Date" hint="Defaults to the simulated today"><Input type="date" value={f.date ?? ""} onChange={(e) => setF({ ...f, date: e.target.value })} /></Field>
        </FormGrid>
        <Field label="Summary"><Textarea value={f.summary ?? ""} onChange={(e) => setF({ ...f, summary: e.target.value })} /></Field>
      </div>
    </Modal>
  );
}

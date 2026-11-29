import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { LayoutGrid, Plus, Rows3 } from "lucide-react";
import { useApp, useData } from "../hooks/useApp";
import { api, qs } from "../services/api";
import { Badge, Button, Card, ErrorBox, Loading, Notice, PageHeader, Sim, StatusBadge } from "../components/shared/ui";
import { DataTable } from "../components/shared/DataTable";
import { Modal } from "../components/shared/Modal";
import { Field, FormGrid, Input, Select, Textarea } from "../components/forms/Fields";
import { STAGES, Row } from "../types";
import { fmtDate, lakh, rupees, titleCase } from "../utils/format";

export default function Pipeline() {
  const { mode } = useApp();
  return mode === "active" ? <ActivePipeline /> : <HistoricalPipeline />;
}

function ActivePipeline() {
  const { team, campaigns, bump } = useApp();
  const [sp, setSp] = useSearchParams();
  const [f, setF] = useState({ search: "", stage: "", campaign_id: "", owner_id: "", support_type: "" });
  const [view, setView] = useState<"table" | "kanban">("table");
  const [edit, setEdit] = useState<Row | "new" | null>(null);
  const { data, loading, error, reload } = useData<Row[]>("/api/active/opportunities" + qs(f));
  const openId = sp.get("open");
  useEffect(() => { if (openId && data) { const o = data.find((x) => x.id === openId); if (o) { setEdit(o); setSp({}, { replace: true }); } } }, [openId, data]);
  const total = useMemo(() => (data ?? []).filter((o) => o.stage !== "lost" && o.stage !== "withdrawn" && o.support_type === "cash").reduce((a, o) => a + (o.stage === "signed" ? o.signed_value : o.proposed_value), 0), [data]);
  const setStage = async (o: Row, stage: string) => {
    if (stage === "signed" && !(o.signed_value || o.proposed_value)) { setEdit(o); return; }
    try { await api.post(`/api/active/opportunities/${o.id}/stage`, { stage }); bump(); } catch (e: any) { alert(e.message); }
  };
  return (
    <div className="space-y-4">
      <PageHeader title="Sponsorship pipeline" subtitle="Commercial deal stage is tracked separately from payment status (see Finance)." actions={<>
        <div className="inline-flex border border-line rounded-md overflow-hidden">
          <button className={`px-2.5 py-1.5 ${view === "table" ? "bg-forest text-white" : "bg-white"}`} onClick={() => setView("table")} aria-label="Table view"><Rows3 size={14} /></button>
          <button className={`px-2.5 py-1.5 ${view === "kanban" ? "bg-forest text-white" : "bg-white"}`} onClick={() => setView("kanban")} aria-label="Kanban view"><LayoutGrid size={14} /></button>
        </div>
        <Button variant="primary" onClick={() => setEdit("new")}><Plus size={14} />New opportunity</Button></>} />
      <Card pad={false}>
        <div className="p-3 flex flex-wrap gap-2 items-end border-b border-line">
          <Input placeholder="Search sponsor, opportunity, industry…" value={f.search} onChange={(e) => setF({ ...f, search: e.target.value })} className="!w-[260px]" />
          <Select value={f.stage} onChange={(v) => setF({ ...f, stage: v })} placeholder="All stages" options={STAGES.map((s) => ({ value: s.key, label: s.label }))} className="!w-[180px]" />
          <Select value={f.campaign_id} onChange={(v) => setF({ ...f, campaign_id: v })} placeholder="All campaigns" options={campaigns.map((c) => ({ value: c.id, label: c.name }))} className="!w-[240px]" />
          <Select value={f.owner_id} onChange={(v) => setF({ ...f, owner_id: v })} placeholder="All owners" options={team.map((t) => ({ value: t.id, label: t.name }))} className="!w-[160px]" />
          <Select value={f.support_type} onChange={(v) => setF({ ...f, support_type: v })} placeholder="Cash + in-kind" options={[{ value: "cash", label: "Cash" }, { value: "in_kind", label: "In-kind" }]} className="!w-[140px]" />
          <div className="ml-auto text-[12.5px] text-stone">{data?.length ?? 0} opportunities · open+signed cash value {lakh(total)}</div>
        </div>
        {loading ? <Loading /> : error ? <div className="p-3"><ErrorBox error={error} onRetry={reload} /></div> : view === "table" ? (
          <DataTable rows={data!} onRowClick={setEdit} maxHeight="calc(100vh - 290px)" cols={[
            { key: "s", header: "Sponsor", render: (o) => <div><div className="font-medium">{o.sponsor}<Sim on={o.simulated} /></div><div className="text-[11.5px] text-stone">{o.id} · {o.industry}</div></div> },
            { key: "c", header: "Campaign", render: (o) => <span className="text-[12.5px]">{o.campaign}{o.agency && <div className="text-[11px] text-stone">via {o.agency}</div>}{o.talent && <div className="text-[11px] text-stone">via {o.talent}</div>}</span> },
            { key: "p", header: "Package", render: (o) => titleCase(o.package) },
            { key: "t", header: "Type", render: (o) => <Badge tone={o.support_type === "cash" ? "green" : "amber"}>{o.support_type === "cash" ? "Cash" : "In-kind"}</Badge> },
            { key: "pv", header: "Proposed", align: "right", render: (o) => rupees(o.proposed_value) },
            { key: "sv", header: "Signed", align: "right", render: (o) => (o.stage === "signed" ? rupees(o.signed_value) : "—") },
            { key: "o", header: "Owner", render: (o) => o.owner },
            { key: "st", header: "Stage", render: (o) => (
              <select aria-label="Change stage" value={o.stage} onClick={(e) => e.stopPropagation()} onChange={(e) => setStage(o, e.target.value)} className="border border-line rounded px-1.5 py-1 text-[12.5px] bg-white">
                {STAGES.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}
              </select>) },
            { key: "a", header: "Stage age", align: "right", render: (o) => <span className={o.stalled ? "text-terracotta font-semibold" : ""} title={o.stalled ? "Over 14 days in one stage" : ""}>{o.stage_age_days ?? "—"}d{o.stalled && " ⚠"}</span> },
            { key: "x", header: "Expected close", render: (o) => fmtDate(o.expected_close) },
            { key: "n", header: "Next action", render: (o) => (o.next_action ? <span className="text-[12.5px]">{o.next_action}</span> : ["signed", "lost", "withdrawn"].includes(o.stage) ? "—" : <span className="text-terracotta text-[12px]">missing</span>) },
          ]} />
        ) : (
          <div className="overflow-x-auto"><div className="flex gap-3 p-3 min-w-max">
            {STAGES.map((s) => {
              const items = data!.filter((o) => o.stage === s.key);
              return (
                <div key={s.key} className="w-[236px] shrink-0 bg-paper rounded-md border border-line">
                  <div className="px-2.5 py-2 flex items-center justify-between text-[12.5px] font-medium border-b border-line"><span>{s.label}</span><Badge>{items.length}</Badge></div>
                  <div className="p-2 space-y-2 max-h-[calc(100vh-340px)] overflow-y-auto">
                    {items.map((o) => (
                      <button key={o.id} onClick={() => setEdit(o)} className="block w-full text-left bg-white border border-line rounded p-2 hover:border-forest">
                        <div className="font-medium text-[12.5px]">{o.sponsor}</div>
                        <div className="text-[11.5px] text-stone">{o.campaign}</div>
                        <div className="flex justify-between mt-1 text-[12px]"><span className="num">{o.support_type === "cash" ? lakh(o.stage === "signed" ? o.signed_value : o.proposed_value) : "in-kind"}</span><span className={o.stalled ? "text-terracotta" : "text-stone"}>{o.stage_age_days}d{o.stalled && " ⚠"}</span></div>
                      </button>
                    ))}
                  </div>
                </div>
              );
            })}
          </div></div>
        )}
      </Card>
      {edit && <OppModal opp={edit === "new" ? null : edit} onClose={() => setEdit(null)} />}
    </div>
  );
}

export function OppModal({ opp, onClose, preset }: { opp: Row | null; onClose: () => void; preset?: Row }) {
  const { team, campaigns, bump } = useApp();
  const isNew = !opp;
  const [f, setF] = useState<Row>(opp ?? { stage: "prospecting", support_type: "cash", ...preset });
  const [sponsors, setSponsors] = useState<Row[]>([]);
  const [cfg, setCfg] = useState<Row | null>(null);
  const [detail, setDetail] = useState<Row | null>(null);
  const [fin, setFin] = useState<Row | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    api.get("/api/active/sponsors").then(setSponsors).catch(() => {});
    api.get("/api/config").then(setCfg).catch(() => {});
    if (opp) api.get(`/api/active/opportunities/${opp.id}`).then(setDetail).catch(() => {});
  }, [opp?.id]);
  const set = (k: string) => (v: any) => setF((p) => ({ ...p, [k]: v === "" ? null : v }));
  const camp = campaigns.find((c) => c.id === f.campaign_id);
  const isInkind = camp?.type === "in_kind";
  const save = async () => {
    setErr(null);
    try {
      const body: Row = { campaign_id: f.campaign_id, name: f.name, package: f.package, proposed_value: Number(f.proposed_value || 0), owner_id: f.owner_id, expected_close: f.expected_close, next_action: f.next_action,
        next_action_due: f.next_action_due, notes: f.notes, agency_id: f.agency_id, talent_id: f.talent_id, qualified_date: f.qualified_date, stage: f.stage, stage_note: f.stage_note };
      if (f.stage === "signed") body.signed_value = Number(f.signed_value || f.proposed_value || 0);
      if (isNew) await api.post("/api/active/opportunities", { ...body, sponsor_id: f.sponsor_id, support_type: isInkind ? "in_kind" : "cash" });
      else { if (body.stage === opp!.stage) delete body.stage; await api.patch(`/api/active/opportunities/${opp!.id}`, body); }
      bump(); onClose();
    } catch (e: any) { setErr(e.message); }
  };
  const agencyOpts = [{ value: "AGY-0001", label: "BrandBridge Partners" }, { value: "AGY-0002", label: "Sponsorly India" }];
  const [ag, setAg] = useState<Row[]>(agencyOpts as any), [tal, setTal] = useState<Row[]>([]);
  useEffect(() => { api.get("/api/active/finance").then((r) => { setAg(r.agencies.map((a: Row) => ({ value: a.id, label: a.name }))); setTal(r.talent.map((t: Row) => ({ value: t.id, label: t.name }))); setFin(r); }).catch(() => {}); }, []);
  const pkgs = cfg?.packages ?? [];
  return (
    <Modal wide title={isNew ? "New opportunity" : `${opp!.id} · ${opp!.sponsor}`} onClose={onClose} footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" onClick={save} disabled={isNew && (!f.sponsor_id || !f.campaign_id)}>{isNew ? "Create opportunity" : "Save changes"}</Button></>}>
      <div className="grid grid-cols-3 gap-5">
        <div className="col-span-2 space-y-3">
          {err && <Notice tone="terracotta">{err}</Notice>}
          <FormGrid>
            {isNew && <Field label="Sponsor"><Select value={f.sponsor_id ?? ""} onChange={set("sponsor_id")} placeholder="Select sponsor…" options={sponsors.map((s) => ({ value: s.id, label: `${s.name} · ${s.industry}` }))} /></Field>}
            <Field label="Primary acquisition campaign" hint="One campaign gets financial credit; assists are noted below."><Select value={f.campaign_id ?? ""} onChange={set("campaign_id")} placeholder="Select campaign…" options={campaigns.map((c) => ({ value: c.id, label: c.name }))} /></Field>
            <Field label="Stage"><Select value={f.stage} onChange={set("stage")} options={STAGES.map((s) => ({ value: s.key, label: s.label }))} /></Field>
            <Field label="Package"><Select value={f.package ?? ""} onChange={(v) => { set("package")(v); const p = pkgs.find((x: Row) => x.key === v); if (p && p.price_inr && !f.proposed_value) set("proposed_value")(p.price_inr); }} placeholder="— select —" options={pkgs.map((p: Row) => ({ value: p.key, label: `${p.name}${p.price_inr ? ` (${lakh(p.price_inr)})` : ""}` }))} /></Field>
            <Field label={isInkind ? "Proposed validated value (₹, in-kind)" : "Proposed value (₹)"}><Input type="number" min={0} value={f.proposed_value ?? ""} onChange={(e) => set("proposed_value")(e.target.value)} /></Field>
            {f.stage === "signed" && !isInkind && <Field label="Signed value (₹)" hint="Contract value — not cash received."><Input type="number" min={0} value={f.signed_value ?? ""} onChange={(e) => set("signed_value")(e.target.value)} /></Field>}
            <Field label="Owner"><Select value={f.owner_id ?? ""} onChange={set("owner_id")} placeholder="— unassigned —" options={team.map((t) => ({ value: t.id, label: t.name }))} /></Field>
            <Field label="Expected closing date"><Input type="date" value={f.expected_close ?? ""} onChange={(e) => set("expected_close")(e.target.value)} /></Field>
            <Field label="Next action"><Input value={f.next_action ?? ""} onChange={(e) => set("next_action")(e.target.value)} /></Field>
            <Field label="Next action due"><Input type="date" value={f.next_action_due ?? ""} onChange={(e) => set("next_action_due")(e.target.value)} /></Field>
            {camp?.config_key === "aggregators" && <Field label="Agency (commission)"><Select value={f.agency_id ?? ""} onChange={set("agency_id")} placeholder="— none —" options={ag as any} /></Field>}
            {camp?.config_key === "talent" && <Field label="Talent partner"><Select value={f.talent_id ?? ""} onChange={set("talent_id")} placeholder="— none —" options={tal as any} /></Field>}
            <Field label="Qualified on" hint="Auto-set when the deal reaches Discovery or later; editable."><Input type="date" value={f.qualified_date ?? ""} onChange={(e) => set("qualified_date")(e.target.value)} /></Field>
          </FormGrid>
          <Field label="Notes / negotiation log"><Textarea value={f.notes ?? ""} onChange={(e) => set("notes")(e.target.value)} /></Field>
          {!isNew && f.stage !== opp!.stage && <Field label="Note for this stage change"><Input value={f.stage_note ?? ""} onChange={(e) => set("stage_note")(e.target.value)} placeholder="Why is the stage changing?" /></Field>}
        </div>
        <div className="space-y-3 text-[12.5px]">
          {isNew ? <Notice tone="grey">New records are labelled simulated. After creation you can sign the deal and schedule payments in Finance.</Notice> : (
            <>
              <div><b>Stage history</b>{(detail?.stage_history ?? []).map((h: Row) => <div key={h.id} className="flex justify-between border-b border-[#ECEAE4] py-1"><span>{titleCase(h.stage)}</span><span className="text-stone">{fmtDate(h.entered_date)}</span></div>)}</div>
              {(detail?.payments?.length ?? 0) > 0 && <div><b>Payments</b>{detail!.payments.map((p: Row) => <div key={p.id} className="flex justify-between border-b border-[#ECEAE4] py-1"><span>{rupees(p.scheduled_amount)} · {fmtDate(p.due_date)}</span><StatusBadge value={p.status} /></div>)}</div>}
              <div className="text-stone">Stage age: {opp!.stage_age_days ?? "—"} days{opp!.stalled && <b className="text-terracotta"> (stalled &gt; 14 days)</b>}</div>
            </>
          )}
        </div>
      </div>
    </Modal>
  );
}

function HistoricalPipeline() {
  const { hCutoff } = useApp();
  const [search, setSearch] = useState(""); const [stage, setStage] = useState(""); const [support, setSupport] = useState("");
  const { data, loading, error, reload } = useData<Row[]>("/api/historical/opportunities" + qs({ cutoff: hCutoff }));
  const [sel, setSel] = useState<Row | null>(null);
  const { data: hist } = useData<Row[]>(sel ? `/api/historical/opportunities/${sel.opportunity_id}/history` + qs({ cutoff: hCutoff }) : null);
  const rows = (data ?? []).filter((o) => (!stage || o.stage === stage) && (!support || o.support_type === support) && (!search || `${o.brand_name} ${o.opportunity_name} ${o.opportunity_id}`.toLowerCase().includes(search.toLowerCase())));
  const stages = [...new Set((data ?? []).map((o) => o.stage).filter(Boolean))];
  return (
    <div className="space-y-4">
      <PageHeader title="Historical opportunities — CampusFest 2025" subtitle="Latest full-state version per opportunity at the snapshot cutoff. Read-only." />
      <Notice tone="grey">Historical stages use the workbook's definitions (prospecting → contacted → proposal sent → negotiating → partner confirmed / lost / withdrawn). Confirmed value is not cash received.</Notice>
      <Card pad={false}>
        <div className="p-3 flex gap-2 border-b border-line">
          <Input placeholder="Search brand or opportunity…" value={search} onChange={(e) => setSearch(e.target.value)} className="!w-[260px]" />
          <Select value={stage} onChange={setStage} placeholder="All stages" options={stages.map((s: string) => ({ value: s, label: titleCase(s) }))} className="!w-[180px]" />
          <Select value={support} onChange={setSupport} placeholder="Cash + in-kind" options={[{ value: "cash", label: "Cash" }, { value: "in_kind", label: "In-kind" }]} className="!w-[140px]" />
          <div className="ml-auto text-[12.5px] text-stone self-center">{rows.length} of {data?.length ?? 0}</div>
        </div>
        {loading ? <Loading /> : error ? <ErrorBox error={error} onRetry={reload} /> : <DataTable rows={rows.map((r: Row) => ({ ...r, id: r.opportunity_id }) as Row)} onRowClick={setSel} maxHeight="calc(100vh - 300px)" cols={[
          { key: "id", header: "ID", render: (o) => o.opportunity_id }, { key: "b", header: "Brand", render: (o) => <b>{o.brand_name}</b> },
          { key: "c", header: "Originating campaign", render: (o) => o.originating_campaign_name }, { key: "t", header: "Support", render: (o) => <Badge tone={o.support_type === "cash" ? "green" : "amber"}>{titleCase(o.support_type)}</Badge> },
          { key: "s", header: "Latest stage", render: (o) => (o.stage ? <StatusBadge value={o.stage === "partner_confirmed" ? "signed" : o.stage} label={titleCase(o.stage)} /> : "Unknown") },
          { key: "p", header: "Proposed", align: "right", render: (o) => rupees(o.proposed_value_inr) }, { key: "v", header: "Confirmed value", align: "right", render: (o) => rupees(o.confirmed_value_inr) },
          { key: "ow", header: "Owner", render: (o) => o.owner_name ?? "N/A" }, { key: "cr", header: "Created", render: (o) => fmtDate(o.created_at) },
        ]} />}
      </Card>
      {sel && <Modal title={`${sel.opportunity_id} · ${sel.opportunity_name}`} onClose={() => setSel(null)}>
        <p className="text-stone mb-2">State versions through the cutoff (each row is a full state; never summed).</p>
        <DataTable rows={(hist ?? []).map((h: Row) => ({ ...h, id: h.history_id }) as Row)} cols={[{ key: "d", header: "Effective (IST)", render: (h) => h.effective_at }, { key: "s", header: "Stage", render: (h) => titleCase(h.stage) }, { key: "p", header: "Proposed", align: "right", render: (h) => rupees(h.proposed_value_inr) }, { key: "c", header: "Confirmed", align: "right", render: (h) => rupees(h.confirmed_value_inr) }, { key: "o", header: "Owner", render: (h) => h.owner_name }]} />
      </Modal>}
    </div>
  );
}

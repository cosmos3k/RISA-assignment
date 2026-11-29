import { useEffect, useState } from "react";
import { useApp } from "../../hooks/useApp";
import { api } from "../../services/api";
import { Button, Notice, StatusBadge } from "../shared/ui";
import { Modal } from "../shared/Modal";
import { Field, FormGrid, Input, Select, Textarea } from "./Fields";
import { STAGES, Row } from "../../types";
import { fmtDate, lakh, rupees, titleCase } from "../../utils/format";

/** Create / edit an opportunity. Stage changes are logged server-side with timestamps; signing never counts as cash. */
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
            {camp?.key === "aggregators" && <Field label="Agency (commission)"><Select value={f.agency_id ?? ""} onChange={set("agency_id")} placeholder="— none —" options={ag as any} /></Field>}
            {camp?.key === "talent" && <Field label="Talent partner"><Select value={f.talent_id ?? ""} onChange={set("talent_id")} placeholder="— none —" options={tal as any} /></Field>}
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


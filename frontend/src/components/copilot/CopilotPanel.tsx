import { Fragment, ReactNode, useEffect, useRef, useState } from "react";
import { Bot, Check, ListPlus, Loader2, RefreshCw, Send, Sparkles, SquarePen, X } from "lucide-react";
import { api } from "../../services/api";
import { useApp } from "../../hooks/useApp";
import { Badge, Button, Notice, cx } from "../shared/ui";
import { Field, Input, Select, Textarea } from "../forms/Fields";
import { Row } from "../../types";

const STARTERS = [
  "How much cash have we collected, and are we on track?",
  "Compare all five strategies — which gives the most cash per rupee?",
  "Why is Sponsorly India underperforming?",
  "What should the team prioritize this week?",
  "What if our average deal size rises 20%?",
  "What did CampusFest 2025 teach us?",
];

interface Msg { id: string; role: "user" | "assistant"; content: string; evidence?: Row[]; proposals?: Row[]; error?: string; resolved?: Record<string, { state: "confirmed" | "cancelled"; taskId?: string }> }
const KEY = "sponsoros.copilot.v1";
const uid = () => Math.random().toString(36).slice(2, 10);

function inline(t: string): ReactNode[] {
  return t.split(/(\*\*[^*]+\*\*)/g).map((p, i) => (p.startsWith("**") && p.endsWith("**") ? <b key={i}>{p.slice(2, -2)}</b> : <Fragment key={i}>{p}</Fragment>));
}
/** Tiny safe markdown: paragraphs, bullets and bold. No HTML is ever injected. */
function Md({ text }: { text: string }) {
  const blocks: ReactNode[] = []; let list: string[] = [];
  const flush = () => { if (list.length) { blocks.push(<ul key={blocks.length} className="list-disc pl-5 space-y-0.5">{list.map((l, i) => <li key={i}>{inline(l)}</li>)}</ul>); list = []; } };
  text.split("\n").forEach((raw) => {
    const line = raw.trim();
    const m = line.match(/^[*\-•]\s+(.*)$/);
    if (m) { list.push(m[1]); return; }
    flush();
    if (!line) return;
    blocks.push(/^source:/i.test(line) ? <p key={blocks.length} className="text-[11.5px] text-stone">{inline(line)}</p> : <p key={blocks.length}>{inline(line)}</p>);
  });
  flush();
  return <div className="space-y-1.5 text-[13px] leading-relaxed">{blocks}</div>;
}

function ProposalCard({ p, state, onResolve }: { p: Row; state?: { state: string; taskId?: string }; onResolve: (s: { state: "confirmed" | "cancelled"; taskId?: string }) => void }) {
  const { team, campaigns, bump } = useApp();
  const [f, setF] = useState<Row>({ title: p.title, description: p.description, owner_id: p.owner_id ?? "", priority: p.priority, due_date: p.due_date });
  const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  if (state?.state === "confirmed") return <div className="border border-forest/40 bg-forest-soft rounded-md p-2.5 text-[12.5px] flex items-center gap-2"><Check size={14} className="text-forest" />Task created{state.taskId ? ` (${state.taskId})` : ""}: <b>{p.title}</b></div>;
  if (state?.state === "cancelled") return <div className="border border-line bg-paper rounded-md p-2.5 text-[12.5px] text-stone">Proposal cancelled — nothing was created.</div>;
  const confirm = async () => {
    setBusy(true); setErr(null);
    try { const r = await api.post("/api/copilot/tasks/confirm", { proposal_id: p.proposal_id, title: f.title, description: f.description, owner_id: f.owner_id || null, priority: f.priority, due_date: f.due_date, campaign_id: p.campaign_id, opportunity_id: p.opportunity_id }); bump(); onResolve({ state: "confirmed", taskId: r.id }); }
    catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };
  const cancel = async () => { try { await api.post("/api/copilot/tasks/cancel", { proposal_id: p.proposal_id }); } catch { /* proposal may already be gone */ } onResolve({ state: "cancelled" }); };
  return (
    <div className="border border-forest rounded-md bg-white p-3 space-y-2">
      <div className="flex items-center gap-1.5 text-[12px] font-semibold text-forest"><ListPlus size={14} />Proposed task — not saved until you confirm</div>
      {err && <Notice tone="terracotta">{err}</Notice>}
      <Field label="Title"><Input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
      <Field label="Description"><Textarea rows={3} value={f.description ?? ""} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field>
      <div className="grid grid-cols-3 gap-2">
        <Field label="Owner"><Select value={f.owner_id} onChange={(v) => setF({ ...f, owner_id: v })} placeholder="Unassigned" options={team.map((t) => ({ value: t.id, label: t.name }))} /></Field>
        <Field label="Priority"><Select value={f.priority} onChange={(v) => setF({ ...f, priority: v })} options={["high", "medium", "low"].map((x) => ({ value: x, label: x }))} /></Field>
        <Field label="Deadline"><Input type="date" value={f.due_date} onChange={(e) => setF({ ...f, due_date: e.target.value })} /></Field>
      </div>
      <div className="text-[11.5px] text-stone space-y-0.5">
        {(p.strategy || p.sponsor) && <div>Related: {[p.strategy, p.sponsor].filter(Boolean).join(" · ")}</div>}
        <div><b>Why:</b> {p.reason}</div>
      </div>
      <div className="flex gap-2 justify-end"><Button size="sm" onClick={cancel} disabled={busy}>Cancel</Button><Button size="sm" variant="primary" onClick={confirm} disabled={busy || !f.title}>{busy ? "Saving…" : "Confirm & create task"}</Button></div>
    </div>
  );
}

export default function CopilotPanel({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [msgs, setMsgs] = useState<Msg[]>(() => { try { return JSON.parse(sessionStorage.getItem(KEY) || "[]"); } catch { return []; } });
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<Row | null>(null);
  const [needCode, setNeedCode] = useState(false); const [code, setCode] = useState("");
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => { try { sessionStorage.setItem(KEY, JSON.stringify(msgs.slice(-40))); } catch { /* ignore */ } }, [msgs]);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, busy, open]);
  useEffect(() => { if (open) api.get("/api/copilot/status").then(setStatus).catch(() => setStatus({ enabled: false, unreachable: true })); }, [open]);

  const ask = async (text: string, base: Msg[] = msgs) => {
    const t = text.trim(); if (!t || busy) return;
    const next = [...base, { id: uid(), role: "user" as const, content: t }];
    setMsgs(next); setInput(""); setBusy(true);
    try {
      const history = next.filter((m) => !m.error).map((m) => ({ role: m.role, content: m.content })).slice(-12);
      const r = await api.post("/api/copilot/chat", { messages: history });
      setMsgs([...next, { id: uid(), role: "assistant", content: r.reply, evidence: r.evidence, proposals: r.proposals }]);
    } catch (e: any) {
      if (e.status === 401) setNeedCode(true);
      setMsgs([...next, { id: uid(), role: "assistant", content: "", error: e.message }]);
    } finally { setBusy(false); }
  };
  const retry = () => { const base = msgs.filter((m) => !m.error); const last = base[base.length - 1]; if (last?.role === "user") ask(last.content, base.slice(0, -1)); };
  const resolve = (mid: string, pid: string, s: { state: "confirmed" | "cancelled"; taskId?: string }) => setMsgs((ms) => ms.map((m) => (m.id === mid ? { ...m, resolved: { ...(m.resolved ?? {}), [pid]: s } } : m)));
  const disabled = status && !status.enabled;

  return (
    <aside aria-hidden={!open} className={cx("fixed top-0 right-0 z-40 h-full w-[460px] max-w-full bg-white border-l border-line shadow-2xl flex flex-col transition-transform duration-200", open ? "translate-x-0" : "translate-x-full")}>
      <div className="flex items-center justify-between px-4 py-3 border-b border-line">
        <div className="flex items-center gap-2"><div className="w-7 h-7 rounded-md bg-forest flex items-center justify-center"><Sparkles size={14} color="#F8F7F3" /></div>
          <div><div className="font-semibold leading-tight">Growth Copilot</div><div className="text-[11px] text-stone leading-tight">AI · answers from live SponsorOS data</div></div></div>
        <div className="flex items-center gap-1">
          <Button size="sm" variant="ghost" onClick={() => { setMsgs([]); setInput(""); }} title="Start a new conversation"><SquarePen size={14} />New</Button>
          <Button size="sm" variant="ghost" onClick={onClose} aria-label="Close copilot"><X size={16} /></Button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {disabled && <Notice tone="amber">{status?.unreachable ? "Cannot reach the server." : "The AI copilot is not configured on this server (the AI API key is missing)."} The rest of SponsorOS works normally.</Notice>}
        {!msgs.length && (
          <div className="space-y-3">
            <div className="text-[13px] text-ink/80">Ask about cash collected, forecast gaps, strategies, agencies, sponsors, payments or what-if scenarios. I can also propose tasks — you confirm before anything is saved. I only read data; I never change it.</div>
            <div className="flex flex-col gap-1.5">{STARTERS.map((s) => <button key={s} disabled={!!disabled || busy} onClick={() => ask(s)} className="text-left text-[12.5px] border border-line rounded-md px-3 py-2 hover:bg-paper disabled:opacity-50">{s}</button>)}</div>
          </div>
        )}
        {msgs.map((m) => m.role === "user" ? (
          <div key={m.id} className="flex justify-end"><div className="bg-forest text-white rounded-lg rounded-br-sm px-3 py-2 max-w-[85%] text-[13px] whitespace-pre-wrap">{m.content}</div></div>
        ) : m.error ? (
          <div key={m.id} className="space-y-1.5"><Notice tone="terracotta"><b>Couldn't get an answer.</b> {m.error}</Notice>{!needCode && <Button size="sm" onClick={retry} disabled={busy}><RefreshCw size={12} />Retry</Button>}</div>
        ) : (
          <div key={m.id} className="flex gap-2"><div className="w-6 h-6 rounded-full bg-forest-soft flex items-center justify-center shrink-0 mt-0.5"><Bot size={13} className="text-forest" /></div>
            <div className="flex-1 min-w-0 space-y-2">
              <div className="bg-paper border border-line rounded-lg rounded-tl-sm px-3 py-2"><Md text={m.content} /></div>
              {m.evidence && m.evidence.length > 0 && <div className="flex flex-wrap gap-1">{m.evidence.map((e, i) => <Badge key={i} tone={e.data_type?.startsWith("HISTORICAL") || e.tool === "get_historical" ? "amber" : "grey"} title={`${e.source ?? ""}${e.as_of ? ` · as of ${e.as_of}` : ""}`}>{e.label}{e.campaign_day ? ` · day ${e.campaign_day}` : ""}</Badge>)}</div>}
              {m.proposals?.map((p) => <ProposalCard key={p.proposal_id} p={p} state={m.resolved?.[p.proposal_id]} onResolve={(s) => resolve(m.id, p.proposal_id, s)} />)}
            </div></div>
        ))}
        {busy && <div className="flex items-center gap-2 text-stone text-[12.5px]"><Loader2 size={14} className="animate-spin" />Looking up live data and thinking…</div>}
        <div ref={endRef} />
      </div>

      {needCode && (
        <div className="px-4 pb-2"><Notice tone="amber">This demo requires an access code for the AI copilot.
          <div className="flex gap-2 mt-2"><Input type="password" placeholder="Access code" value={code} onChange={(e) => setCode(e.target.value)} /><Button size="sm" variant="primary" onClick={() => { try { sessionStorage.setItem("sponsoros.access", code.trim()); } catch { /* ignore */ } setNeedCode(false); retry(); }}>Save & retry</Button></div></Notice></div>
      )}
      <form className="border-t border-line p-3 flex gap-2 items-end" onSubmit={(e) => { e.preventDefault(); ask(input); }}>
        <textarea aria-label="Ask the Growth Copilot" value={input} maxLength={1200} rows={2} disabled={!!disabled} placeholder={disabled ? "AI copilot unavailable" : "Ask about performance, strategies, payments…"}
          onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(input); } }}
          className="flex-1 resize-none border border-line rounded-[5px] px-2.5 py-1.5 text-[13px] focus:border-forest" />
        <Button variant="primary" type="submit" disabled={busy || !input.trim() || !!disabled} aria-label="Send"><Send size={14} /></Button>
      </form>
    </aside>
  );
}

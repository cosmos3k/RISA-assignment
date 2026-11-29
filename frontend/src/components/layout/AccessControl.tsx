import { useCallback, useEffect, useState } from "react";
import { Lock, LockOpen } from "lucide-react";
import { api } from "../../services/api";
import { useApp } from "../../hooks/useApp";
import { Modal } from "../shared/Modal";
import { Badge, Button, Notice } from "../shared/ui";
import { Input } from "../forms/Fields";

/** Public demo protection: dashboards are readable by everyone; changes need the evaluator access code (entered once). */
export default function AccessControl() {
  const { bump } = useApp();
  const [st, setSt] = useState<{ write_protected: boolean; authorized: boolean } | null>(null);
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { api.get("/api/access/status").then(setSt).catch(() => setSt(null)); }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { const h = () => { load(); setOpen(true); }; window.addEventListener("sponsoros:access-required", h); return () => window.removeEventListener("sponsoros:access-required", h); }, [load]);
  if (!st || !st.write_protected) return null;
  const save = async () => {
    setErr(null);
    const prev = localStorage.getItem("sponsoros.access");
    try {
      localStorage.setItem("sponsoros.access", code.trim());
      await api.post("/api/access/verify");
      setOpen(false); setCode(""); load(); bump();
    } catch (e: any) {
      if (prev) localStorage.setItem("sponsoros.access", prev); else localStorage.removeItem("sponsoros.access");
      setErr("That access code was not accepted.");
    }
  };
  const logout = () => { localStorage.removeItem("sponsoros.access"); load(); };
  return (
    <>
      {st.authorized
        ? <button onClick={logout} title="Editing enabled for this browser. Click to lock again." className="inline-flex items-center gap-1"><Badge tone="green"><LockOpen size={11} className="mr-1" />Editing enabled</Badge></button>
        : <button onClick={() => setOpen(true)} title="This public demo is read-only until you enter the evaluator access code" className="inline-flex items-center gap-1"><Badge tone="amber"><Lock size={11} className="mr-1" />Read-only · enter access code</Badge></button>}
      {open && (
        <Modal title="Evaluator access code" onClose={() => setOpen(false)} footer={<><Button onClick={() => setOpen(false)}>Cancel</Button><Button variant="primary" disabled={!code.trim()} onClick={save}>Unlock editing</Button></>}>
          <div className="space-y-3">
            <p className="text-[13px]">Everyone can browse every dashboard. To make changes — edit deals, record payments, create tasks or use <b>Ask AI</b> — enter the access code supplied with the submission. You only need to do this once per browser.</p>
            {err && <Notice tone="terracotta">{err}</Notice>}
            <Input type="password" autoFocus placeholder="Access code" value={code} onChange={(e) => setCode(e.target.value)} onKeyDown={(e) => e.key === "Enter" && code.trim() && save()} />
          </div>
        </Modal>
      )}
    </>
  );
}

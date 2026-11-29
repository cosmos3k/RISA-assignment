import { createContext, useCallback, useContext, useEffect, useRef, useState, ReactNode } from "react";
import { api } from "../services/api";
import { Mode, Row } from "../types";

interface AppState {
  mode: Mode; setMode: (m: Mode) => void;
  settings: Row | null; updateSettings: (patch: Row) => Promise<void>;
  version: number; bump: () => void;
  team: Row[]; campaigns: Row[];
  hCutoff: string; setHCutoff: (s: string) => void;
}
const Ctx = createContext<AppState>(null as any);
export const useApp = () => useContext(Ctx);

export function AppProvider({ children }: { children: ReactNode }) {
  const [mode, setModeState] = useState<Mode>(() => (localStorage.getItem("sponsoros.mode") as Mode) || "active");
  const [settings, setSettings] = useState<Row | null>(null);
  const [version, setVersion] = useState(0);
  const [team, setTeam] = useState<Row[]>([]);
  const [campaigns, setCampaigns] = useState<Row[]>([]);
  const [hCutoff, setHCutoff] = useState("");
  const bump = useCallback(() => setVersion((v) => v + 1), []);
  const setMode = (m: Mode) => { localStorage.setItem("sponsoros.mode", m); setModeState(m); };

  useEffect(() => {
    api.get("/api/active/settings").then(setSettings).catch(() => {});
    api.get("/api/active/team").then(setTeam).catch(() => {});
    api.get("/api/active/campaigns").then((r) => setCampaigns(r.campaigns)).catch(() => {});
  }, [version]);

  const updateSettings = async (patch: Row) => { setSettings(await api.put("/api/active/settings", patch)); bump(); };
  return <Ctx.Provider value={{ mode, setMode, settings, updateSettings, version, bump, team, campaigns, hCutoff, setHCutoff }}>{children}</Ctx.Provider>;
}

/** Fetch with loading/error state; refetches whenever any mutation bumps the global version or the path changes. */
export function useData<T = any>(path: string | null) {
  const { version } = useApp();
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const seq = useRef(0);
  const load = useCallback(() => {
    if (!path) return;
    const my = ++seq.current;
    setLoading(true);
    api.get<T>(path).then((d) => { if (my === seq.current) { setData(d); setError(null); } })
      .catch((e) => { if (my === seq.current) setError(e.message); })
      .finally(() => { if (my === seq.current) setLoading(false); });
  }, [path]);
  useEffect(load, [load, version]);
  return { data, loading: loading && !data, refreshing: loading, error, reload: load };
}

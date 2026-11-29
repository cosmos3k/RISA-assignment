import { NavLink, Outlet } from "react-router-dom";
import { BarChart3, Briefcase, CalendarClock, CheckSquare, Database, FlaskConical, Landmark, LayoutDashboard, Megaphone, Users } from "lucide-react";
import { useApp } from "../../hooks/useApp";
import { Select, Input } from "../forms/Fields";
import { Badge, cx } from "../shared/ui";
import { fmtDate } from "../../utils/format";

const NAV = [
  { to: "/", label: "Overview", icon: LayoutDashboard, both: true },
  { to: "/pipeline", label: "Sponsorship Pipeline", icon: Briefcase, both: true },
  { to: "/crm", label: "Sponsor CRM", icon: Users, both: true },
  { to: "/campaigns", label: "Campaigns", icon: Megaphone, both: true },
  { to: "/experiments", label: "Experiments & Insights", icon: FlaskConical },
  { to: "/finance", label: "Finance & Collections", icon: Landmark },
  { to: "/tasks", label: "Tasks", icon: CheckSquare },
  { to: "/planner", label: "Growth Planner", icon: BarChart3, both: true },
  { to: "/methodology", label: "Data & Methodology", icon: Database, both: true },
];

export default function Layout() {
  const { mode, setMode, settings, updateSettings, hCutoff, setHCutoff } = useApp();
  const active = mode === "active";
  const day = settings ? Math.round((new Date(settings.as_of_date).getTime() - new Date(settings.campaign_start).getTime()) / 86400000) + 1 : null;
  const left = settings ? Math.round((new Date(settings.festival_start).getTime() - new Date(settings.as_of_date).getTime()) / 86400000) : null;
  return (
    <div className="flex h-full">
      <aside className="w-[232px] shrink-0 bg-[#F1EFE9] border-r border-line flex flex-col">
        <div className="px-4 pt-4 pb-3">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-md bg-forest flex items-center justify-center"><BarChart3 size={15} color="#F8F7F3" /></div>
            <div><div className="font-semibold text-[15px] leading-none">SponsorOS</div><div className="text-[11px] text-stone mt-1">Sponsorship Growth Center</div></div>
          </div>
        </div>
        <nav className="px-2 flex-1 overflow-y-auto">
          {NAV.map((n) => {
            const disabled = !active && !n.both;
            return (
              <NavLink key={n.to} to={n.to} end={n.to === "/"} className={({ isActive }) => cx("flex items-center gap-2.5 px-2.5 py-2 rounded-[5px] mb-0.5 text-[13px]", isActive ? "bg-white text-forest font-semibold border border-line" : "text-ink/80 hover:bg-white/70 border border-transparent", disabled && "opacity-50")}>
                <n.icon size={15} />{n.label}
                {disabled && <span className="ml-auto text-[10px] text-stone">active only</span>}
              </NavLink>
            );
          })}
        </nav>
        <div className="p-3 text-[11px] text-stone border-t border-line leading-snug">
          RISA Labs Growth APM Assignment · Challenge B<br />Kartik Vaishnav · IIT Bombay
        </div>
      </aside>
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="bg-white border-b border-line px-5 py-2.5 flex items-center gap-4 flex-wrap">
          <div>
            <div className="font-semibold">{active ? "CampusFest Mumbai" : "CampusFest 2025"}</div>
            <div className="text-[11.5px] text-stone">{active ? "Active campaign · simulated 90-day sponsorship drive" : "Historical analysis · original workbook, read-only"}</div>
          </div>
          <div className="inline-flex rounded-md border border-line overflow-hidden text-[12.5px]" role="tablist" aria-label="Workspace">
            {(["historical", "active"] as const).map((m) => (
              <button key={m} role="tab" aria-selected={mode === m} onClick={() => setMode(m)} className={cx("px-3 py-1.5", mode === m ? "bg-forest text-white" : "bg-white text-stone hover:bg-paper")}>
                {m === "historical" ? "Historical · CampusFest 2025" : "Active · CampusFest Mumbai"}
              </button>
            ))}
          </div>
          <div className="ml-auto flex items-center gap-3">
            {active && settings ? (
              <>
                <div className="flex items-center gap-1.5" title="Simulated 'today'. Drives overdue, stage age and forecast. Not the computer clock.">
                  <span className="text-[11.5px] text-stone">As of</span>
                  <Input type="date" value={settings.as_of_date} onChange={(e) => e.target.value && updateSettings({ as_of_date: e.target.value })} className="!w-[140px] !py-1" aria-label="Simulated as-of date" />
                </div>
                <Badge tone="grey">Day {day} of {settings.campaign_days}</Badge>
                <Badge tone={left !== null && left < 21 ? "terracotta" : "grey"}>{left} days to festival ({fmtDate(settings.festival_start)})</Badge>
                <Select value={settings.target_case} onChange={(v) => updateSettings({ target_case: v })} options={[{ value: "base", label: "Base target" }, { value: "stretch", label: "Stretch target" }]} className="!w-[130px] !py-1" aria-label="Target case" />
              </>
            ) : (
              <div className="flex items-center gap-1.5" title="Snapshot date: end of that day in Asia/Kolkata. Nothing after it is included.">
                <span className="text-[11.5px] text-stone">Snapshot cutoff</span>
                <Input type="date" min="2025-01-15" max="2025-04-20" value={hCutoff} onChange={(e) => setHCutoff(e.target.value)} className="!w-[140px] !py-1" />
                {hCutoff && <button className="text-[12px] text-forest underline" onClick={() => setHCutoff("")}>latest</button>}
              </div>
            )}
          </div>
        </header>
        {active && <div className="bg-amber-soft text-[#6b4d16] text-[12px] px-5 py-1 border-b border-amber/30">Simulated demonstration workspace — all active-campaign records are simulated and kept separate from the historical workbook. Dates use the as-of date above, not the computer clock.</div>}
        <main className="flex-1 overflow-y-auto p-5"><Outlet /></main>
      </div>
    </div>
  );
}

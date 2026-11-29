import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { BarChart3, Compass, Database, History, IndianRupee, LayoutDashboard, ListChecks, Sparkles, Users } from "lucide-react";
import { useApp } from "../../hooks/useApp";
import { Select, Input } from "../forms/Fields";
import { Badge, Button, cx } from "../shared/ui";
import { fmtDate } from "../../utils/format";
import CopilotPanel from "../copilot/CopilotPanel";
import AccessControl from "./AccessControl";

const MAIN = [
  { to: "/", label: "Overview", q: "Are we on track?", icon: LayoutDashboard },
  { to: "/sponsors", label: "Sponsors", q: "Who should we prioritize?", icon: Users },
  { to: "/strategies", label: "Growth Strategies", q: "What is working?", icon: Compass },
  { to: "/revenue", label: "Revenue", q: "Collected vs pending", icon: IndianRupee },
  { to: "/actions", label: "Action Center", q: "What do we do next?", icon: ListChecks },
];
const LOWER = [
  { to: "/history", label: "Historical Analysis", q: "CampusFest 2025 data", icon: History },
  { to: "/methodology", label: "Data & Methodology", q: "How numbers are built", icon: Database },
];

function Item({ n }: { n: (typeof MAIN)[number] }) {
  return (
    <NavLink to={n.to} end={n.to === "/"} className={({ isActive }) => cx("flex items-start gap-2.5 px-2.5 py-2 rounded-[5px] mb-0.5 border", isActive ? "bg-white text-forest border-line" : "text-ink/85 hover:bg-white/70 border-transparent")}>
      {({ isActive }) => (<><n.icon size={16} className="mt-0.5 shrink-0" /><span><span className={cx("block text-[13.5px] leading-tight", isActive && "font-semibold")}>{n.label}</span><span className="block text-[11px] text-stone leading-tight mt-0.5">{n.q}</span></span></>)}
    </NavLink>
  );
}

export default function Layout() {
  const { settings, updateSettings, serverUp, recheck } = useApp();
  const [ai, setAi] = useState(false);
  const day = settings ? Math.round((new Date(settings.as_of_date).getTime() - new Date(settings.campaign_start).getTime()) / 86400000) + 1 : null;
  const left = settings ? Math.round((new Date(settings.festival_start).getTime() - new Date(settings.as_of_date).getTime()) / 86400000) : null;
  return (
    <div className="flex h-full">
      <aside className="w-[228px] shrink-0 bg-[#F1EFE9] border-r border-line flex flex-col">
        <div className="px-4 pt-4 pb-4 flex items-center gap-2">
          <div className="w-7 h-7 rounded-md bg-forest flex items-center justify-center"><BarChart3 size={15} color="#F8F7F3" /></div>
          <div><div className="font-semibold text-[15px] leading-none">SponsorOS</div><div className="text-[11px] text-stone mt-1">Sponsorship Growth Center</div></div>
        </div>
        <nav className="px-2 flex-1">{MAIN.map((n) => <Item key={n.to} n={n} />)}</nav>
        <nav className="px-2 pb-2 border-t border-line pt-2">{LOWER.map((n) => <Item key={n.to} n={n} />)}</nav>
        <div className="p-3 text-[11px] text-stone border-t border-line leading-snug">RISA Labs Growth APM · Challenge B<br />Kartik Vaishnav · IIT Bombay</div>
      </aside>
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="bg-white border-b border-line px-5 py-2.5 flex items-center gap-4 flex-wrap">
          <div>
            <div className="font-semibold flex items-center gap-2">CampusFest Mumbai <Badge tone="amber" title="All campaign records are simulated demonstration data, kept separate from the historical workbook">Simulated campaign</Badge></div>
            <div className="text-[11.5px] text-stone">90-day sponsorship drive · goal: maximize cash collected before the festival</div>
          </div>
          <div className="ml-auto flex items-center gap-3 flex-wrap">
          {settings && (<>
              <Badge tone="grey">Day {day} of {settings.campaign_days}</Badge>
              <Badge tone={left !== null && left < 21 ? "terracotta" : "grey"}>{left} days to festival ({fmtDate(settings.festival_start)})</Badge>
              <label className="flex items-center gap-1.5" title="The simulated 'today'. It drives overdue payments, deal age and the forecast. It is not your computer's clock.">
                <span className="text-[11.5px] text-stone">Today (simulated)</span>
                <Input type="date" value={settings.as_of_date} onChange={(e) => e.target.value && updateSettings({ as_of_date: e.target.value })} className="!w-[140px] !py-1" aria-label="Simulated as-of date" />
              </label>
              <Select value={settings.target_case} onChange={(v) => updateSettings({ target_case: v })} options={[{ value: "base", label: "Base target (₹28.05L)" }, { value: "stretch", label: "Stretch target (₹47.25L)" }]} className="!w-[190px] !py-1" aria-label="Target case" />
          </>)}
            <AccessControl />
            <Button variant="primary" onClick={() => setAi((v) => !v)} aria-label="Ask AI" aria-expanded={ai}><Sparkles size={14} />Ask AI</Button>
          </div>
        </header>
        {serverUp === false && (
          <div className="bg-terracotta-soft text-terracotta text-[12.5px] px-5 py-2 border-b border-terracotta/30 flex items-center gap-3">
            <b>The SponsorOS server is not responding.</b> Locally, start it with <code>./start.sh</code> (it serves the app at http://localhost:8000). Data is not lost — it is stored in the database.
            <Button size="sm" onClick={recheck}>Retry</Button>
          </div>
        )}
        <main className="flex-1 overflow-y-auto p-5"><Outlet /></main>
      </div>
      <CopilotPanel open={ai} onClose={() => setAi(false)} />
    </div>
  );
}

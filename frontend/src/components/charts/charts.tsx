import { Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis, Cell } from "recharts";
import { lakh, num, pct } from "../../utils/format";
import { Row } from "../../types";

export const C = { forest: "#294D3B", terracotta: "#B46B4C", amber: "#C2944D", stone: "#77746F", line: "#D8D5CE", ink: "#242424" };
const axis = { fontSize: 11, fill: C.stone };

export function FunnelBars({ stages, cashLabel }: { stages: Row[]; cashLabel?: string }) {
  const max = Math.max(...stages.map((s) => Math.max(s.actual, s.plan || 0)), 1);
  return (
    <div className="space-y-2.5">
      {stages.map((s) => (
        <div key={s.key}>
          <div className="flex items-baseline justify-between text-[12.5px]">
            <span className="font-medium">{s.label}</span>
            <span className="num text-stone">
              <b className="text-ink">{num(s.actual)}</b>{s.plan ? <> / {num(s.plan)} plan ({pct(s.pct_of_plan, 0)})</> : null}
              {s.conv_actual !== undefined && s.conv_actual !== null && <> · conv {pct(s.conv_actual)}{s.conv_plan !== null && s.conv_plan !== undefined && <span title="Exact plan ratio"> vs plan {pct(s.conv_plan)}</span>}</>}
            </span>
          </div>
          <div className="relative h-4 bg-[#F1EFE9] rounded">
            {s.plan ? <div className="absolute inset-y-0 left-0 rounded bg-[#E3DFD6]" style={{ width: `${(s.plan / max) * 100}%` }} /> : null}
            <div className="absolute inset-y-0 left-0 rounded bg-forest" style={{ width: `${(s.actual / max) * 100}%` }} />
          </div>
        </div>
      ))}
      {cashLabel && <div className="pt-1 text-[12.5px] border-t border-line flex justify-between"><span className="font-medium">Pre-festival cash collected <span className="text-stone">(rupees, not a count)</span></span><b className="num">{cashLabel}</b></div>}
    </div>
  );
}

export function CashTrajectory({ data, today }: { data: Row[]; today: number }) {
  return (
    <ResponsiveContainer width="100%" height={250}>
      <LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="#ECEAE4" vertical={false} />
        <XAxis dataKey="day" tick={axis} tickLine={false} axisLine={{ stroke: C.line }} label={{ value: "Campaign day", position: "insideBottomRight", offset: -2, fontSize: 11, fill: C.stone }} />
        <YAxis tick={axis} tickLine={false} axisLine={false} tickFormatter={(v) => lakh(v)} width={56} />
        <Tooltip formatter={(v: any, n: string) => [lakh(v), n]} labelFormatter={(d) => `Day ${d}`} contentStyle={{ fontSize: 12, borderColor: C.line }} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        <ReferenceLine x={today} stroke={C.stone} strokeDasharray="3 3" label={{ value: "As of", fontSize: 11, fill: C.stone, position: "top" }} />
        <Line type="monotone" dataKey="planned" name="Planned (assumed curve)" stroke={C.stone} strokeDasharray="5 4" dot={false} strokeWidth={1.5} />
        <Line type="monotone" dataKey="actual" name="Actual verified" stroke={C.forest} dot={false} strokeWidth={2.4} connectNulls={false} />
        <Line type="monotone" dataKey="projected" name="Projected (forecast)" stroke={C.terracotta} strokeDasharray="2 3" dot={false} strokeWidth={2} connectNulls={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}

export function CampaignBars({ rows }: { rows: Row[] }) {
  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="#ECEAE4" vertical={false} />
        <XAxis dataKey="short" tick={axis} tickLine={false} axisLine={{ stroke: C.line }} />
        <YAxis tick={axis} tickLine={false} axisLine={false} tickFormatter={(v) => lakh(v)} width={56} />
        <Tooltip formatter={(v: any, n: string) => [lakh(v), n]} contentStyle={{ fontSize: 12, borderColor: C.line }} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        <Bar dataKey="target" name="Target" fill="#E3DFD6" radius={[2, 2, 0, 0]} />
        <Bar dataKey="collected" name="Cash collected" fill={C.forest} radius={[2, 2, 0, 0]} />
        <Bar dataKey="forecast" name="Forecast" fill={C.amber} radius={[2, 2, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function HistTimeline({ data }: { data: Row[] }) {
  return (
    <ResponsiveContainer width="100%" height={230}>
      <ComposedChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="#ECEAE4" vertical={false} />
        <XAxis dataKey="date" tick={axis} tickLine={false} axisLine={{ stroke: C.line }} tickFormatter={(d) => d.slice(5)} />
        <YAxis tick={axis} tickLine={false} axisLine={false} width={32} />
        <Tooltip contentStyle={{ fontSize: 12, borderColor: C.line }} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        <Line type="monotone" dataKey="conversations" name="Conversations (brands)" stroke={C.amber} dot={false} strokeWidth={2} />
        <Line type="monotone" dataKey="qualified_brands" name="Qualified brands" stroke={C.forest} dot={false} strokeWidth={2} />
        <Line type="monotone" dataKey="confirmed_partnerships" name="Confirmed partnerships" stroke={C.terracotta} dot={false} strokeWidth={2} />
        <Line type="stepAfter" dataKey="qualified_goal" name="Qualified goal" stroke={C.forest} strokeDasharray="4 3" dot={false} />
        <Line type="stepAfter" dataKey="confirmed_goal" name="Confirmed goal" stroke={C.terracotta} strokeDasharray="4 3" dot={false} />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

export function SimpleBars({ data, dataKey, nameKey, color = C.forest, fmt = (v: any) => String(v), height = 200, highlight }: { data: Row[]; dataKey: string; nameKey: string; color?: string; fmt?: (v: any) => string; height?: number; highlight?: (r: Row) => string | undefined }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="#ECEAE4" vertical={false} />
        <XAxis dataKey={nameKey} tick={axis} tickLine={false} axisLine={{ stroke: C.line }} interval={0} />
        <YAxis tick={axis} tickLine={false} axisLine={false} tickFormatter={fmt} width={48} />
        <Tooltip formatter={(v: any) => fmt(v)} contentStyle={{ fontSize: 12, borderColor: C.line }} />
        <Bar dataKey={dataKey} radius={[2, 2, 0, 0]}>{data.map((r, i) => <Cell key={i} fill={highlight?.(r) || color} />)}</Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

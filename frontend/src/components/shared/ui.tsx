import { ReactNode, ButtonHTMLAttributes } from "react";
import { AlertTriangle, Info as InfoIcon, Loader2 } from "lucide-react";

export const cx = (...a: (string | false | null | undefined)[]) => a.filter(Boolean).join(" ");

export function Card({ title, subtitle, actions, children, className, pad = true }: { title?: ReactNode; subtitle?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string; pad?: boolean }) {
  return (
    <section className={cx("bg-surface border border-line rounded-md", className)}>
      {(title || actions) && (
        <header className="flex items-start justify-between gap-3 px-4 pt-3 pb-2">
          <div>
            <h3 className="text-[13.5px] font-semibold text-ink">{title}</h3>
            {subtitle && <p className="text-[12px] text-stone mt-0.5">{subtitle}</p>}
          </div>
          {actions && <div className="flex items-center gap-2 shrink-0">{actions}</div>}
        </header>
      )}
      <div className={pad ? "px-4 pb-4" : ""}>{children}</div>
    </section>
  );
}

type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "ghost" | "danger"; size?: "sm" | "md" };
export function Button({ variant = "secondary", size = "md", className, ...p }: BtnProps) {
  const v = {
    primary: "bg-forest text-white hover:bg-[#1f3a2c] border-forest",
    secondary: "bg-white text-ink hover:bg-paper border-line",
    ghost: "bg-transparent text-stone hover:text-ink hover:bg-paper border-transparent",
    danger: "bg-white text-terracotta hover:bg-terracotta-soft border-line",
  }[variant];
  return <button {...p} className={cx("inline-flex items-center justify-center gap-1.5 border rounded-[5px] font-medium disabled:opacity-50 disabled:cursor-not-allowed transition-colors", size === "sm" ? "px-2 py-1 text-[12px]" : "px-3 py-1.5 text-[13px]", v, className)} />;
}

const TONES: Record<string, string> = {
  green: "bg-forest-soft text-forest", terracotta: "bg-terracotta-soft text-terracotta", amber: "bg-amber-soft text-[#8a6420]", grey: "bg-[#EEECE6] text-stone", ink: "bg-ink text-white",
};
export function Badge({ children, tone = "grey", title }: { children: ReactNode; tone?: keyof typeof TONES | string; title?: string }) {
  return <span title={title} className={cx("inline-flex items-center px-1.5 py-0.5 rounded text-[11.5px] font-medium whitespace-nowrap", TONES[tone] || TONES.grey)}>{children}</span>;
}

export const STATUS_TONE: Record<string, string> = {
  scale: "green", change: "amber", stop: "terracotta", collecting_data: "grey", insufficient_evidence: "amber", not_started: "grey", completed: "ink",
  signed: "green", lost: "terracotta", withdrawn: "grey", negotiating: "amber", proposal_sent: "amber",
  paid: "green", partial: "amber", overdue: "terracotta", scheduled: "grey", pending_verification: "amber",
  high: "terracotta", medium: "amber", low: "grey", active: "green", paused: "amber", todo: "grey", in_progress: "amber", blocked: "terracotta",
  delivered: "green", in_transit: "amber", confirmed: "green", proposed: "grey", failed: "terracotta",
};
export const StatusBadge = ({ value, label }: { value: string; label?: string }) => (
  <Badge tone={STATUS_TONE[value] || "grey"}>{label ?? value.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase())}</Badge>
);

export const Sim = ({ on = true }: { on?: boolean | number }) => (on ? <span title="Simulated demonstration record" className="ml-1.5 align-middle text-[10px] px-1 py-px rounded border border-line text-stone uppercase tracking-wide">sim</span> : null);

export function Info({ text }: { text: string }) {
  return <span title={text} className="inline-flex align-middle ml-1 text-stone cursor-help"><InfoIcon size={12} /></span>;
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return <div className="flex items-center gap-2 text-stone p-6"><Loader2 className="animate-spin" size={16} />{label}</div>;
}
export function ErrorBox({ error, onRetry }: { error: string; onRetry?: () => void }) {
  return (
    <div className="border border-terracotta/40 bg-terracotta-soft text-terracotta rounded-md p-3 flex items-start gap-2">
      <AlertTriangle size={16} className="mt-0.5" /><div className="flex-1"><b>Something went wrong.</b> {error}</div>
      {onRetry && <Button size="sm" onClick={onRetry}>Retry</Button>}
    </div>
  );
}
export const Empty = ({ children }: { children: ReactNode }) => <div className="text-stone text-center py-8">{children}</div>;
export const Notice = ({ children, tone = "amber" }: { children: ReactNode; tone?: "amber" | "green" | "terracotta" | "grey" }) => (
  <div className={cx("rounded-md px-3 py-2 text-[12.5px] border", tone === "amber" && "bg-amber-soft border-amber/30 text-[#6b4d16]", tone === "green" && "bg-forest-soft border-forest/20 text-forest", tone === "terracotta" && "bg-terracotta-soft border-terracotta/30 text-terracotta", tone === "grey" && "bg-[#F1EFE9] border-line text-stone")}>{children}</div>
);

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="flex items-end justify-between gap-4 mb-4">
      <div><h1 className="text-[19px] font-semibold tracking-tight">{title}</h1>{subtitle && <p className="text-stone mt-0.5">{subtitle}</p>}</div>
      <div className="flex items-center gap-2">{actions}</div>
    </div>
  );
}

export function Progress({ value, tone = "forest", max = 1 }: { value: number | null; tone?: string; max?: number }) {
  const w = value === null ? 0 : Math.max(0, Math.min(100, (value / max) * 100));
  const col = tone === "terracotta" ? "bg-terracotta" : tone === "amber" ? "bg-amber" : "bg-forest";
  return <div className="h-1.5 rounded bg-[#ECEAE4] overflow-hidden"><div className={cx("h-full rounded", col)} style={{ width: `${w}%` }} /></div>;
}

/** Progressive disclosure: advanced details stay hidden until requested. */
export function Disclosure({ title, hint, children, defaultOpen = false }: { title: ReactNode; hint?: ReactNode; children: ReactNode; defaultOpen?: boolean }) {
  return (
    <details open={defaultOpen} className="group bg-surface border border-line rounded-md">
      <summary className="cursor-pointer list-none px-4 py-2.5 flex items-center gap-2 select-none">
        <span className="text-stone transition-transform group-open:rotate-90">▸</span>
        <span className="font-semibold text-[13.5px]">{title}</span>
        {hint && <span className="text-[12px] text-stone">{hint}</span>}
      </summary>
      <div className="px-4 pb-4 pt-1">{children}</div>
    </details>
  );
}

export function Tabs({ tabs, value, onChange }: { tabs: { key: string; label: ReactNode }[]; value: string; onChange: (k: string) => void }) {
  return (
    <div className="inline-flex border border-line rounded-md overflow-hidden text-[13px] bg-white" role="tablist">
      {tabs.map((t) => (
        <button key={t.key} role="tab" aria-selected={value === t.key} onClick={() => onChange(t.key)} className={cx("px-3.5 py-1.5", value === t.key ? "bg-forest text-white" : "hover:bg-paper")}>{t.label}</button>
      ))}
    </div>
  );
}

/** Plain-language decision labels used across the product. */
export const DECISION: Record<string, { label: string; tone: string }> = {
  scale: { label: "Scale", tone: "green" }, change: { label: "Change", tone: "amber" }, stop: { label: "Stop", tone: "terracotta" },
  collecting_data: { label: "Collect more data", tone: "grey" }, insufficient_evidence: { label: "Collect more data", tone: "grey" }, not_started: { label: "Not started", tone: "grey" }, completed: { label: "Completed", tone: "ink" },
};
export const DecisionBadge = ({ status }: { status?: string | null }) => {
  if (!status) return <span className="text-stone">—</span>;
  const d = DECISION[status] ?? { label: status, tone: "grey" };
  return <Badge tone={d.tone} title={status === "insufficient_evidence" ? "Review date reached but not enough observations yet" : undefined}>{d.label}</Badge>;
};

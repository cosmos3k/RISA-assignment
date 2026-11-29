import { ReactNode } from "react";
import { Info, cx } from "../shared/ui";

export function Kpi({ label, value, sub, tone, info, emphasis }: { label: string; value: ReactNode; sub?: ReactNode; tone?: "good" | "bad" | "warn"; info?: string; emphasis?: boolean }) {
  return (
    <div className={cx("bg-surface border rounded-md px-3.5 py-3", emphasis ? "border-forest" : "border-line")}>
      <div className="text-[11.5px] text-stone font-medium">{label}{info && <Info text={info} />}</div>
      <div className={cx("text-[22px] font-semibold num mt-0.5 leading-tight", tone === "bad" && "text-terracotta", tone === "good" && "text-forest", tone === "warn" && "text-[#8a6420]")}>{value}</div>
      {sub && <div className="text-[12px] text-stone mt-0.5">{sub}</div>}
    </div>
  );
}

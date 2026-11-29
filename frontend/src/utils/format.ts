/** Indian currency / number formatting helpers. */
const inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

export const rupees = (v: number | null | undefined, empty = "N/A") =>
  v === null || v === undefined || Number.isNaN(v) ? empty : `${v < 0 ? "-" : ""}₹${inr.format(Math.abs(Math.round(v)))}`;

/** Compact lakh/crore form: ₹28.05L, ₹1.10Cr */
export const lakh = (v: number | null | undefined, empty = "N/A") => {
  if (v === null || v === undefined || Number.isNaN(v)) return empty;
  const a = Math.abs(v), s = v < 0 ? "-" : "";
  if (a >= 1e7) return `${s}₹${(a / 1e7).toFixed(2)}Cr`;
  if (a >= 1e5) return `${s}₹${(a / 1e5).toFixed(2)}L`;
  if (a >= 1e3) return `${s}₹${(a / 1e3).toFixed(1)}K`;
  return `${s}₹${Math.round(a)}`;
};

export const pct = (v: number | null | undefined, digits = 1, empty = "N/A") =>
  v === null || v === undefined || Number.isNaN(v) ? empty : `${(v * 100).toFixed(digits)}%`;

export const num = (v: number | null | undefined, empty = "N/A") => (v === null || v === undefined ? empty : inr.format(v));

export const fmtDate = (s?: string | null) => {
  if (!s) return "—";
  const d = new Date(s.length <= 10 ? s + "T00:00:00" : s.replace(" ", "T"));
  return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
};

export const titleCase = (s?: string | null) => (s ? s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()) : "—");

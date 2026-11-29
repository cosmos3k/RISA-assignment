import { ReactNode } from "react";
import { Empty } from "./ui";

export interface Col<T> { key: string; header: ReactNode; render: (r: T) => ReactNode; align?: "right" | "left"; width?: string }
export function DataTable<T extends Record<string, any>>({ cols, rows, onRowClick, empty = "No records match the current filters.", maxHeight }: { cols: Col<T>[]; rows: T[]; onRowClick?: (r: T) => void; empty?: string; maxHeight?: string }) {
  if (!rows.length) return <Empty>{empty}</Empty>;
  return (
    <div className="overflow-auto" style={{ maxHeight }}>
      <table>
        <thead><tr>{cols.map((c) => <th key={c.key} style={{ textAlign: c.align, width: c.width }}>{c.header}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r.id ?? i} className={`row ${onRowClick ? "cursor-pointer" : ""}`} onClick={() => onRowClick?.(r)}>
              {cols.map((c) => <td key={c.key} className={c.align === "right" ? "text-right num" : ""}>{c.render(r)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

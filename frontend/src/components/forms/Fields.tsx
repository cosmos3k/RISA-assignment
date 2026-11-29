import { ReactNode } from "react";
import { cx } from "../shared/ui";

const base = "w-full border border-line rounded-[5px] bg-white px-2.5 py-1.5 text-[13px] focus:border-forest";
export function Field({ label, hint, children, className }: { label: string; hint?: string; children: ReactNode; className?: string }) {
  return (
    <label className={cx("block", className)}>
      <span className="block text-[11.5px] font-medium text-stone mb-1">{label}</span>
      {children}
      {hint && <span className="block text-[11px] text-stone mt-0.5">{hint}</span>}
    </label>
  );
}
export const Input = (p: React.InputHTMLAttributes<HTMLInputElement>) => <input {...p} className={cx(base, p.className)} />;
export const Textarea = (p: React.TextareaHTMLAttributes<HTMLTextAreaElement>) => <textarea rows={3} {...p} className={cx(base, p.className)} />;
export function Select({ options, value, onChange, placeholder, className, ...rest }: { options: { value: string; label: string }[]; value: string; onChange: (v: string) => void; placeholder?: string; className?: string } & Omit<React.SelectHTMLAttributes<HTMLSelectElement>, "onChange" | "value">) {
  return (
    <select {...rest} value={value ?? ""} onChange={(e) => onChange(e.target.value)} className={cx(base, className)}>
      {placeholder !== undefined && <option value="">{placeholder}</option>}
      {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
    </select>
  );
}
export const FormGrid = ({ children }: { children: ReactNode }) => <div className="grid grid-cols-2 gap-3">{children}</div>;

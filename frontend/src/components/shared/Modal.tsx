import { ReactNode, useEffect } from "react";
import { X } from "lucide-react";
import { Button } from "./ui";

export function Modal({ title, onClose, children, footer, wide }: { title: string; onClose: () => void; children: ReactNode; footer?: ReactNode; wide?: boolean }) {
  useEffect(() => {
    const h = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-ink/30 p-6 overflow-y-auto" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div role="dialog" aria-modal="true" aria-label={title} className={`bg-white border border-line rounded-md shadow-lg w-full ${wide ? "max-w-4xl" : "max-w-xl"} mt-8`}>
        <div className="flex items-center justify-between px-4 py-3 border-b border-line">
          <h2 className="text-[15px] font-semibold">{title}</h2>
          <Button variant="ghost" size="sm" onClick={onClose} aria-label="Close"><X size={16} /></Button>
        </div>
        <div className="p-4">{children}</div>
        {footer && <div className="px-4 py-3 border-t border-line flex justify-end gap-2 bg-paper rounded-b-md">{footer}</div>}
      </div>
    </div>
  );
}

/** Right-hand side drawer for record details. */
export function Drawer({ title, subtitle, onClose, children }: { title: string; subtitle?: ReactNode; onClose: () => void; children: ReactNode }) {
  useEffect(() => {
    const h = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-40 bg-ink/25" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <aside role="dialog" aria-modal="true" aria-label={title} className="absolute right-0 top-0 h-full w-full max-w-[760px] bg-white border-l border-line shadow-xl flex flex-col">
        <div className="flex items-start justify-between px-5 py-3.5 border-b border-line">
          <div><h2 className="text-[16px] font-semibold">{title}</h2>{subtitle && <div className="text-[12.5px] text-stone mt-0.5">{subtitle}</div>}</div>
          <Button variant="ghost" size="sm" onClick={onClose} aria-label="Close"><X size={16} /></Button>
        </div>
        <div className="flex-1 overflow-y-auto p-5 space-y-4">{children}</div>
      </aside>
    </div>
  );
}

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

import { useApp } from "../../hooks/useApp";
import { Button, Card } from "./ui";
import { PageHeader } from "./ui";

/** Pages that operate on the editable simulated workspace show this in Historical mode (historical records are immutable). */
export default function ActiveOnly({ title }: { title: string }) {
  const { setMode } = useApp();
  return (
    <div>
      <PageHeader title={title} />
      <Card><div className="py-8 text-center space-y-3">
        <p className="text-stone max-w-xl mx-auto">This module manages editable operational records (payments, tasks, experiments), which only exist in the simulated <b>Active Campaign — CampusFest Mumbai</b> workspace. The historical CampusFest 2025 data is read-only and contains no cash-receipt records.</p>
        <Button variant="primary" onClick={() => setMode("active")}>Switch to Active Campaign</Button>
      </div></Card>
    </div>
  );
}

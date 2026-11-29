export type Row = Record<string, any>;
export type Mode = "active" | "historical";
export const STAGES: { key: string; label: string }[] = [
  { key: "prospecting", label: "Prospecting" }, { key: "contacted", label: "Contacted" }, { key: "discovery", label: "Conversation / Discovery" },
  { key: "proposal_sent", label: "Proposal sent" }, { key: "negotiating", label: "Negotiating" }, { key: "signed", label: "Signed / Confirmed" },
  { key: "lost", label: "Lost" }, { key: "withdrawn", label: "Withdrawn" },
];
export const TASK_STATUS = [{ key: "todo", label: "To do" }, { key: "in_progress", label: "In progress" }, { key: "blocked", label: "Blocked" }, { key: "completed", label: "Completed" }];

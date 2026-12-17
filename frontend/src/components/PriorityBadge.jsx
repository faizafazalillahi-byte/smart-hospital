export const PRIORITY = {
  1: { label: "Critical", cls: "bg-red-600 text-white" },
  2: { label: "High", cls: "bg-orange-500 text-white" },
  3: { label: "Medium", cls: "bg-yellow-300 text-yellow-900" },
  4: { label: "Low", cls: "bg-green-500 text-white" },
};

// if triaged = false, show "Not triaged" (the priority is the default Medium for now)
export default function PriorityBadge({ priority, triaged = true }) {
  if (!triaged) {
    return (
      <span data-testid="priority-badge" className="rounded-full border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-slate-500">
        Not triaged
      </span>
    );
  }
  const p = PRIORITY[priority] || PRIORITY[3];
  return (
    <span data-testid="priority-badge" className={`rounded-full px-2.5 py-1 text-xs font-bold ${p.cls}`}>
      {p.label}
    </span>
  );
}

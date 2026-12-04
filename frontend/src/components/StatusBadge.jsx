const STATUS = {
  waiting: ["Waiting", "bg-amber-100 text-amber-800"],
  in_consultation: ["In consultation", "bg-sky-100 text-sky-800"],
  completed: ["Completed", "bg-green-100 text-green-800"],
  cancelled: ["Cancelled", "bg-slate-200 text-slate-600"],
  no_show: ["No show", "bg-red-100 text-red-700"],
};

export default function StatusBadge({ status }) {
  const [label, cls] = STATUS[status] || [status, "bg-slate-100 text-slate-700"];
  return <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${cls}`}>{label}</span>;
}

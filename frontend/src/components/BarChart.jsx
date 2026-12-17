// Sada bar chart (koi library nahi). items: [{label, value, value2?, title?}]
// value = bari (halki) bar, value2 = us ke andar ka hissa (gehra)
export default function BarChart({ items, height = 150, testId }) {
  const max = Math.max(1, ...items.map((i) => i.value));
  return (
    <div className="flex items-end gap-1" style={{ height }} data-testid={testId}>
      {items.map((i) => (
        <div key={i.label} className="flex h-full min-w-0 flex-1 flex-col items-center justify-end gap-1"
          title={i.title || `${i.label}: ${i.value}`}>
          <span className="text-[10px] font-semibold text-slate-600">{i.value || ""}</span>
          <div className="relative w-full overflow-hidden rounded-t bg-teal-100"
            style={{ height: `${(i.value / max) * 70}%`, minHeight: i.value ? 3 : 0 }}>
            {i.value2 ? (
              <div className="absolute bottom-0 w-full bg-teal-600" style={{ height: `${(i.value2 / i.value) * 100}%` }} />
            ) : null}
          </div>
          <span className="text-[10px] text-slate-500">{i.label}</span>
        </div>
      ))}
    </div>
  );
}

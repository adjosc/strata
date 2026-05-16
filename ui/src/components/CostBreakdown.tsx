export function CostBreakdown({ items }: { items: Record<string, number> }) {
  const entries = Object.entries(items);
  const total = entries.reduce((s, [, v]) => s + v, 0) || 1;
  return (
    <ul className="space-y-2">
      {entries.map(([k, v]) => (
        <li key={k}>
          <div className="flex justify-between text-sm">
            <span>{k}</span>
            <span>${v.toFixed(4)}</span>
          </div>
          <div className="mt-1 h-1.5 rounded bg-slate-800">
            <div className="h-full rounded bg-strata-accent" style={{ width: `${(v / total) * 100}%` }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

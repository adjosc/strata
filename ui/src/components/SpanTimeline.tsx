type Span = { name: string; start_ms?: number; duration_ms?: number };

export function SpanTimeline({ spans }: { spans: Span[] }) {
  const items =
    spans.length > 0
      ? spans
      : [
          { name: "orchestrator", start_ms: 0, duration_ms: 50 },
          { name: "triage", start_ms: 50, duration_ms: 20 },
          { name: "tier_d.plan", start_ms: 70, duration_ms: 400 },
        ];
  const maxEnd = Math.max(...items.map((s) => (s.start_ms || 0) + (s.duration_ms || 0)), 1);
  return (
    <div className="space-y-2">
      {items.map((span, i) => {
        const left = ((span.start_ms || 0) / maxEnd) * 100;
        const width = ((span.duration_ms || 10) / maxEnd) * 100;
        return (
          <div key={i} className="grid grid-cols-[120px_1fr] items-center gap-2 text-sm">
            <span className="truncate text-slate-400">{span.name}</span>
            <div className="relative h-6 rounded bg-slate-800">
              <div
                className="absolute top-1 h-4 rounded bg-strata-accent/80"
                style={{ left: `${left}%`, width: `${Math.max(width, 2)}%` }}
                title={`${span.duration_ms}ms`}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

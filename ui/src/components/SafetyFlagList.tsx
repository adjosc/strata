export function SafetyFlagList({ flags }: { flags: string[] }) {
  if (!flags.length) return <p className="text-sm text-slate-500">No safety flags</p>;
  return (
    <ul className="space-y-1">
      {flags.map((f) => (
        <li key={f} className="rounded border border-red-900/50 bg-red-950/30 px-2 py-1 text-sm text-red-200">{f}</li>
      ))}
    </ul>
  );
}

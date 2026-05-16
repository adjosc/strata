import { clsx } from "clsx";

const COLORS: Record<string, string> = {
  PLAYBOOK: "bg-emerald-900 text-emerald-200",
  CACHE: "bg-emerald-800 text-emerald-100",
  TIER_B: "bg-yellow-900 text-yellow-200",
  TIER_C: "bg-orange-900 text-orange-200",
  FULL_LLM: "bg-red-900 text-red-200",
};

export function TierBadge({ tier }: { tier?: string }) {
  const key = tier || "unknown";
  return (
    <span className={clsx("rounded px-2 py-0.5 text-xs font-medium", COLORS[key] || "bg-slate-700 text-slate-200")}>
      {key}
    </span>
  );
}

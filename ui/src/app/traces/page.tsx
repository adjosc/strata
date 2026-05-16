"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api";
import { TierBadge } from "@/components/TierBadge";

export default function TracesPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["traces"],
    queryFn: () => api.traces({ page: "1", page_size: "50" }),
  });
  return (
    <section>
      <h2 className="mb-4 text-xl font-semibold">Traces</h2>
      {isLoading && <p className="text-slate-400">Loading…</p>}
      <table className="w-full overflow-x-auto rounded border border-strata-border text-left text-sm">
        <thead className="bg-strata-panel text-slate-400">
          <tr>
            <th className="p-2">Time</th>
            <th className="p-2">ID</th>
            <th className="p-2">Tier</th>
            <th className="p-2">Latency</th>
            <th className="p-2">Cost</th>
            <th className="p-2">Outcome</th>
          </tr>
        </thead>
        <tbody>
          {(data?.items ?? []).map((t) => (
            <tr key={t.trace_id} className="border-t border-strata-border hover:bg-slate-900/50">
              <td className="p-2">{t.timestamp?.slice(0, 19)}</td>
              <td className="p-2">
                <Link href={`/traces/${t.trace_id}`}>{t.trace_id}</Link>
              </td>
              <td className="p-2">
                <TierBadge tier={t.tier_used} />
              </td>
              <td className="p-2">{t.latency_ms}ms</td>
              <td className="p-2">${t.cost_dollars.toFixed(4)}</td>
              <td className="p-2">{t.outcome}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

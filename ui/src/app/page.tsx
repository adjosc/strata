"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Card } from "@/components/ui/card";
import { api } from "@/lib/api";
import { TierBadge } from "@/components/TierBadge";

export default function DashboardPage() {
  const { data: summary } = useQuery({ queryKey: ["summary"], queryFn: () => api.summary("24h") });
  const { data: slo } = useQuery({ queryKey: ["slo"], queryFn: () => api.slo() });
  const { data: models } = useQuery({ queryKey: ["models"], queryFn: () => api.models() });
  const { data: evalRuns } = useQuery({ queryKey: ["eval-runs"], queryFn: () => api.evalRuns() });
  const latestEval = evalRuns?.runs?.[0];
  const productionModels = Object.entries(models?.models ?? {}).flatMap(([head, versions]) =>
    versions.filter((v) => v.production).map((v) => ({ head, version: v.version, metrics: v.metrics })),
  );
  return (
    <section className="space-y-6">
      <h2 className="text-xl font-semibold">Dashboard</h2>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <p className="text-xs text-slate-400">Requests (24h)</p>
          <p className="text-2xl font-bold">{summary?.request_count ?? "—"}</p>
        </Card>
        <Card>
          <p className="text-xs text-slate-400">Avg latency</p>
          <p className="text-2xl font-bold">{summary?.avg_latency_ms?.toFixed(0) ?? "—"}ms</p>
        </Card>
        <Card>
          <p className="text-xs text-slate-400">Cost (24h)</p>
          <p className="text-2xl font-bold">${summary?.total_cost_dollars?.toFixed(2) ?? "—"}</p>
        </Card>
        <Card>
          <p className="text-xs text-slate-400">Error rate</p>
          <p className="text-2xl font-bold">{((summary?.error_rate ?? 0) * 100).toFixed(1)}%</p>
        </Card>
      </div>
      {summary?.tier_distribution && (
        <Card>
          <h3 className="mb-2 font-medium">Tier distribution</h3>
          <div className="flex flex-wrap gap-2">
            {Object.entries(summary.tier_distribution).map(([tier, count]) => (
              <span key={tier} className="flex items-center gap-1">
                <TierBadge tier={tier} />
                <span className="text-sm">{count}</span>
              </span>
            ))}
          </div>
        </Card>
      )}
      <Card>
        <h3 className="mb-2 font-medium">Model quality</h3>
        {productionModels.length > 0 ? (
          <ul className="text-sm">
            {productionModels.map((m) => (
              <li key={`${m.head}-${m.version}`}>
                {m.head} {m.version}
                {m.metrics?.accuracy != null && ` — acc ${(m.metrics.accuracy * 100).toFixed(1)}%`}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-slate-400">No production ML models. Train via Admin → Models.</p>
        )}
        {latestEval?.aggregated != null && typeof latestEval.aggregated === "object" ? (
          <p className="mt-2 text-xs text-slate-500">
            Latest eval routing accuracy:{" "}
            {Number((latestEval.aggregated as Record<string, number>).routing_accuracy ?? 0).toFixed(3)}
          </p>
        ) : null}
      </Card>
      <Card>
        <h3 className="mb-2 font-medium">SLO status</h3>
        <ul className="grid gap-2 sm:grid-cols-2">
          {(slo?.slos ?? []).map((s) => (
            <li
              key={s.name}
              className={`rounded px-2 py-1 text-sm ${s.met ? "bg-emerald-950 text-emerald-200" : "bg-red-950 text-red-200"}`}
            >
              {s.name}: {(s.compliance * 100).toFixed(1)}%
            </li>
          ))}
        </ul>
      </Card>
      <p className="flex flex-wrap gap-3 text-sm">
        <Link href="/app">User app →</Link>
        <Link href="/performance">Performance →</Link>
        <Link href="/traces">Traces →</Link>
        <Link href="/admin/models">Models →</Link>
      </p>
    </section>
  );
}

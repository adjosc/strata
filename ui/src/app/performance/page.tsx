"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, Legend } from "recharts";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";

export default function PerformancePage() {
  const { data: ts } = useQuery({
    queryKey: ["timeseries", "7d"],
    queryFn: () => api.timeseries("7d", "1h"),
  });
  const { data: runs } = useQuery({ queryKey: ["eval-runs"], queryFn: () => api.evalRuns() });

  const chartData = (ts?.series ?? []).map((p) => ({
    ts: p.ts.slice(5, 16),
    requests: p.request_count,
    latency: p.avg_latency_ms,
    p95: p.latency_ms_p95,
    errors: +(p.error_rate * 100).toFixed(1),
    cost: p.cost_dollars,
  }));

  return (
    <section className="space-y-6">
      <h2 className="text-xl font-semibold">Performance</h2>
      <Card>
        <h3 className="mb-2 font-medium">Traffic (7d, hourly)</h3>
        <ResponsiveContainer width="100%" height={320}>
          <LineChart data={chartData}>
            <XAxis dataKey="ts" tick={{ fontSize: 10 }} />
            <YAxis yAxisId="left" />
            <YAxis yAxisId="right" orientation="right" />
            <Tooltip />
            <Legend />
            <Line yAxisId="left" type="monotone" dataKey="requests" stroke="#3b82f6" name="Requests" />
            <Line yAxisId="left" type="monotone" dataKey="latency" stroke="#22c55e" name="Avg latency ms" />
            <Line yAxisId="left" type="monotone" dataKey="p95" stroke="#a855f7" name="P95 ms" />
            <Line yAxisId="right" type="monotone" dataKey="errors" stroke="#ef4444" name="Error %" />
          </LineChart>
        </ResponsiveContainer>
      </Card>
      <Card>
        <h3 className="mb-2 font-medium">Recent eval runs</h3>
        <ul className="text-sm">
          {(runs?.runs ?? []).slice(0, 5).map((r) => (
            <li key={String(r.run_id)} className="border-b border-strata-border py-1">
              {String(r.run_id).slice(0, 8)} — {String(r.status)} — routing{" "}
              {r.aggregated && typeof r.aggregated === "object"
                ? String((r.aggregated as Record<string, number>).routing_accuracy ?? "—")
                : "—"}
            </li>
          ))}
        </ul>
        <Link href="/eval" className="mt-2 inline-block text-sm text-strata-accent">
          Eval dashboard →
        </Link>
      </Card>
    </section>
  );
}

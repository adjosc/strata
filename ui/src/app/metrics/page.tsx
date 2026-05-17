"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";

export default function MetricsPage() {
  const { data } = useQuery({
    queryKey: ["timeseries", "7d", "6h"],
    queryFn: () => api.timeseries("7d", "6h"),
  });
  const chartData = (data?.series ?? []).map((p) => ({
    ts: p.ts.slice(5, 13),
    requests: p.request_count,
    latency: p.avg_latency_ms,
  }));

  return (
    <section className="space-y-4">
      <h2 className="text-xl font-semibold">Metrics</h2>
      <p className="text-sm text-slate-400">
        <Link href="/performance" className="text-strata-accent underline">
          Full performance view →
        </Link>
      </p>
      <Card>
        <ResponsiveContainer width="100%" height={280}>
          <LineChart data={chartData}>
            <XAxis dataKey="ts" />
            <YAxis />
            <Tooltip />
            <Line type="monotone" dataKey="requests" stroke="#3b82f6" name="Requests" />
            <Line type="monotone" dataKey="latency" stroke="#22c55e" name="Latency ms" />
          </LineChart>
        </ResponsiveContainer>
      </Card>
    </section>
  );
}

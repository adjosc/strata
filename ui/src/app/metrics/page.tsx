"use client";

import { useQuery } from "@tanstack/react-query";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";

export default function MetricsPage() {
  const { data } = useQuery({ queryKey: ["summary", "7d"], queryFn: () => api.summary("7d") });
  const chartData = [{ t: "window", requests: data?.request_count ?? 0, latency: data?.avg_latency_ms ?? 0 }];
  return (
    <section className="space-y-4">
      <h2 className="text-xl font-semibold">Metrics</h2>
      <Card>
        <ResponsiveContainer width="100%" height={280}>
          <LineChart data={chartData}>
            <XAxis dataKey="t" />
            <YAxis />
            <Tooltip />
            <Line type="monotone" dataKey="requests" stroke="#3b82f6" />
            <Line type="monotone" dataKey="latency" stroke="#22c55e" />
          </LineChart>
        </ResponsiveContainer>
      </Card>
    </section>
  );
}

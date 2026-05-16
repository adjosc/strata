"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { DriftChart } from "@/components/DriftChart";

export default function DriftPage() {
  const { data } = useQuery({ queryKey: ["drift"], queryFn: () => api.drift() });
  const reports = (data?.reports as { detector?: string; metric_value?: number }[]) || [];
  const chart = reports.map((r) => ({ name: r.detector || "unknown", score: r.metric_value ?? 0 }));
  return (
    <section className="space-y-4">
      <h2 className="text-xl font-semibold">Drift</h2>
      <Card>
        <DriftChart data={chart} />
      </Card>
      <Card>
        <pre className="overflow-auto text-xs">{JSON.stringify(data, null, 2)}</pre>
      </Card>
    </section>
  );
}

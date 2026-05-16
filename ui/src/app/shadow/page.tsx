"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";

export default function ShadowPage() {
  const { data } = useQuery({ queryKey: ["shadow"], queryFn: () => api.shadowRuns() });
  return (
    <section className="space-y-4">
      <h2 className="text-xl font-semibold">Shadow mode</h2>
      <Card>
        <ul className="text-sm">
          {(data?.items ?? []).map((r) => (
            <li key={r.run_id}>{r.run_id}</li>
          ))}
        </ul>
      </Card>
    </section>
  );
}

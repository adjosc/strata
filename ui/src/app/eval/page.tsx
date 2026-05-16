"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";

export default function EvalPage() {
  const { data } = useQuery({ queryKey: ["eval"], queryFn: () => api.evalDatasets() });
  return (
    <section className="space-y-4">
      <h2 className="text-xl font-semibold">Eval</h2>
      <Card>
        <h3 className="mb-2 font-medium">Golden datasets</h3>
        <ul className="list-inside list-disc text-sm">
          {(data?.datasets ?? []).map((d) => (
            <li key={d}>{d}</li>
          ))}
        </ul>
      </Card>
    </section>
  );
}

"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { CostBreakdown } from "@/components/CostBreakdown";

export default function CostPage() {
  const { data: cost } = useQuery({ queryKey: ["cost"], queryFn: () => api.cost() });
  const { data: budgets } = useQuery({ queryKey: ["budgets"], queryFn: () => api.budgets() });
  return (
    <section className="space-y-4">
      <h2 className="text-xl font-semibold">Cost</h2>
      <Card>
        <p className="text-2xl font-bold">${Number(cost?.total ?? 0).toFixed(2)}</p>
        <p className="text-sm text-slate-400">Total in window</p>
      </Card>
      <Card>
        <h3 className="mb-2 font-medium">By tenant</h3>
        <CostBreakdown items={(cost?.by_tenant as Record<string, number>) || {}} />
      </Card>
      <Card>
        <h3 className="mb-2 font-medium">Budgets</h3>
        <pre className="overflow-auto text-xs">{JSON.stringify(budgets, null, 2)}</pre>
      </Card>
    </section>
  );
}

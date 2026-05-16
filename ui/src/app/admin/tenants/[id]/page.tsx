"use client";

import { useParams } from "next/navigation";
import { Card } from "@/components/ui/card";

export default function TenantDetailPage() {
  const { id } = useParams<{ id: string }>();
  return (
    <section>
      <h3 className="font-medium">Tenant {id}</h3>
      <Card>
        <p className="text-sm text-slate-400">Budgets, policies, and feature flags (stub).</p>
      </Card>
    </section>
  );
}

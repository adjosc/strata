"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api";

export default function TenantsPage() {
  const { data } = useQuery({ queryKey: ["tenants"], queryFn: () => api.tenants() });
  const tenants = (data?.tenants as { id: string; name?: string }[]) || [];
  return (
    <section>
      <h3 className="mb-2 font-medium">Tenants</h3>
      {tenants.length === 0 ? (
        <p className="text-sm text-slate-400">No tenants configured. Add entries to config/json/tenants.json.</p>
      ) : (
        <ul>
          {tenants.map((t) => (
            <li key={t.id}>
              <Link href={`/admin/tenants/${t.id}`}>{t.name || t.id}</Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

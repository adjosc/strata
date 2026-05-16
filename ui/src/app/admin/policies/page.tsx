"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api";

export default function PoliciesListPage() {
  const { data } = useQuery({ queryKey: ["policies"], queryFn: () => api.policies() });
  return (
    <section>
      <header className="mb-4 flex justify-between">
        <h3 className="font-medium">Policies</h3>
        <Link href="/admin/policies/new" className="text-sm text-strata-accent">
          New policy
        </Link>
      </header>
      <ul className="space-y-2">
        {(data?.policies ?? []).map((p) => (
          <li key={p.name}>
            <Link href={`/admin/policies/${p.name}`}>
              {p.name} <span className="text-xs text-slate-500">({p.status})</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

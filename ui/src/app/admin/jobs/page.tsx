"use client";

import { useQuery } from "@tanstack/react-query";

async function fetchJobs() {
  const res = await fetch("/api/jobs");
  if (!res.ok) throw new Error("Failed to load jobs");
  return res.json();
}

export default function AdminJobsPage() {
  const { data } = useQuery({ queryKey: ["admin-jobs"], queryFn: fetchJobs });
  return (
    <section className="space-y-4">
      <h3 className="font-medium">Job queue</h3>
      <ul className="text-sm">
        {(data?.jobs ?? []).map((j: { id: string; job_type: string; status: string }) => (
          <li key={j.id} className="border-b border-strata-border py-1">
            {j.job_type} — {j.status} <span className="text-slate-500">({j.id.slice(0, 8)})</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

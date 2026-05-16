"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";

export default function AuditPage() {
  const { data } = useQuery({ queryKey: ["audit"], queryFn: () => api.audit() });
  return (
    <section>
      <h3 className="mb-2 font-medium">Audit log</h3>
      <Card>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="text-slate-400">
              <th className="p-1">Time</th>
              <th className="p-1">Identity</th>
              <th className="p-1">Action</th>
              <th className="p-1">Target</th>
            </tr>
          </thead>
          <tbody>
            {(data?.entries ?? []).map((e, i) => (
              <tr key={i} className="border-t border-strata-border">
                <td className="p-1">{String(e.timestamp)}</td>
                <td className="p-1">{String(e.identity)}</td>
                <td className="p-1">{String(e.action)}</td>
                <td className="p-1">{String(e.target)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </section>
  );
}

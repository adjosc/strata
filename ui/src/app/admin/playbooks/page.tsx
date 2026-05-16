"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api";

export default function PlaybooksAdminPage() {
  const { data } = useQuery({ queryKey: ["playbooks"], queryFn: () => api.playbooks() });
  return (
    <section>
      <header className="mb-4 flex justify-between">
        <h3 className="font-medium">Playbooks</h3>
        <Link href="/admin/playbooks/new" className="text-sm">
          New
        </Link>
      </header>
      <ul className="space-y-1 text-sm">
        {(data?.playbooks ?? []).map((p) => (
          <li key={p.name}>
            <Link href={`/admin/playbooks/${p.name}`}>
              {p.name} ({p.status})
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

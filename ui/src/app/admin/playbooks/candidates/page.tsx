"use client";

import Link from "next/link";

export default function PlaybookCandidatesPage() {
  const candidates = ["promoted_0", "promoted_1"];
  return (
    <section>
      <h3 className="mb-2 font-medium">Auto-generated candidates</h3>
      <ul className="space-y-2 text-sm">
        {candidates.map((c) => (
          <li key={c} className="rounded border border-strata-border p-2">
            <p className="font-mono">{c}</p>
            <p className="text-slate-400">From promotion job — review YAML in config/yaml/playbooks/candidates/</p>
            <Link href={`/admin/playbooks/${c}`} className="text-strata-accent">
              Edit & approve →
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

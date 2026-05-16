"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/api";
import { YamlEditor } from "@/components/YamlEditor";
import { useAuth } from "@/lib/auth";

const TEMPLATE = `constraints: []
fail_closed: true
`;

export default function NewPolicyPage() {
  const router = useRouter();
  const { canEdit } = useAuth();
  const [name, setName] = useState("default");
  const [content, setContent] = useState(TEMPLATE);
  if (!canEdit) return <p className="text-sm text-slate-400">Editors only.</p>;
  return (
    <section className="space-y-4">
      <input
        className="w-full rounded border border-strata-border bg-strata-panel px-2 py-1"
        value={name}
        onChange={(e) => setName(e.target.value)}
        placeholder="Policy name"
      />
      <YamlEditor value={content} onChange={setContent} />
      <button
        type="button"
        className="rounded bg-strata-accent px-3 py-1 text-sm"
        onClick={async () => {
          await api.savePolicyDraft(name, content);
          router.push(`/admin/policies/${name}`);
        }}
      >
        Save draft
      </button>
    </section>
  );
}

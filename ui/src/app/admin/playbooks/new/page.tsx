"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/api";
import { YamlEditor } from "@/components/YamlEditor";

export default function NewPlaybookPage() {
  const router = useRouter();
  const [name, setName] = useState("my_playbook");
  const [content, setContent] = useState("name: my_playbook\nstates: []\n");
  return (
    <section className="space-y-4">
      <input
        className="w-full rounded border border-strata-border bg-strata-panel px-2 py-1"
        value={name}
        onChange={(e) => setName(e.target.value)}
      />
      <YamlEditor value={content} onChange={setContent} />
      <button
        type="button"
        className="rounded bg-strata-accent px-3 py-1 text-sm"
        onClick={async () => {
          await api.savePlaybookDraft(name, content);
          router.push(`/admin/playbooks/${name}`);
        }}
      >
        Save draft
      </button>
    </section>
  );
}

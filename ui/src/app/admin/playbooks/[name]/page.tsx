"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/api";
import { YamlEditor } from "@/components/YamlEditor";
import { useAuth } from "@/lib/auth";

export default function PlaybookEditorPage() {
  const { name } = useParams<{ name: string }>();
  const { canEdit, canApprove } = useAuth();
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["playbook", name], queryFn: () => api.playbook(name) });
  const [content, setContent] = useState("");
  const draft = useMutation({
    mutationFn: () => api.savePlaybookDraft(name, content || data?.content || ""),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["playbook", name] }),
  });
  const approve = useMutation({
    mutationFn: () => api.approvePlaybook(name),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["playbooks"] }),
  });
  return (
    <section className="space-y-4">
      <h3 className="font-medium">{name}</h3>
      <YamlEditor value={content || data?.content || ""} onChange={setContent} readOnly={!canEdit} />
      {canEdit && (
        <button type="button" className="rounded bg-strata-accent px-3 py-1 text-sm" onClick={() => draft.mutate()}>
          Save draft
        </button>
      )}
      {canApprove && (
        <button type="button" className="ml-2 rounded bg-emerald-700 px-3 py-1 text-sm" onClick={() => approve.mutate()}>
          Approve
        </button>
      )}
    </section>
  );
}

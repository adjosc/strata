"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "@/lib/api";
import { YamlEditor } from "@/components/YamlEditor";
import { useAuth } from "@/lib/auth";

export default function ConfigAdminPage() {
  const { canEdit, canApprove } = useAuth();
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["config"], queryFn: () => api.config() });
  const [content, setContent] = useState("");
  const saveDraft = useMutation({
    mutationFn: () => api.saveConfigDraft(content || data?.content || ""),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["config"] }),
  });
  const deploy = useMutation({ mutationFn: () => api.deployConfig() });
  return (
    <section className="space-y-4">
      <h3 className="font-medium">strata.yaml</h3>
      <YamlEditor value={content || data?.content || ""} onChange={setContent} readOnly={!canEdit} />
      {canEdit && (
        <button type="button" className="rounded bg-strata-accent px-3 py-1 text-sm" onClick={() => saveDraft.mutate()}>
          Save draft
        </button>
      )}
      {canApprove && (
        <button type="button" className="ml-2 rounded bg-emerald-700 px-3 py-1 text-sm" onClick={() => deploy.mutate()}>
          Deploy
        </button>
      )}
    </section>
  );
}

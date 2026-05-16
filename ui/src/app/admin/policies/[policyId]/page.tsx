"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/api";
import { YamlEditor } from "@/components/YamlEditor";
import { useAuth } from "@/lib/auth";

export default function PolicyEditorPage() {
  const { policyId } = useParams<{ policyId: string }>();
  const { canEdit, canApprove } = useAuth();
  const qc = useQueryClient();
  const { data } = useQuery({
    queryKey: ["policy", policyId],
    queryFn: () => api.policy(policyId),
    enabled: !!policyId,
  });
  const [content, setContent] = useState("");
  const draft = useMutation({
    mutationFn: () => api.savePolicyDraft(policyId, content || data?.content || ""),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["policy", policyId] }),
  });
  const approve = useMutation({
    mutationFn: () => api.approvePolicy(policyId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["policies"] }),
  });
  const yaml = content || data?.content || "";
  return (
    <section className="space-y-4">
      <h3 className="font-medium">Policy: {policyId}</h3>
      <p className="text-xs text-slate-500">Status: {data?.status}</p>
      <YamlEditor value={yaml} onChange={setContent} readOnly={!canEdit} />
      {canEdit && (
        <button
          type="button"
          className="rounded bg-strata-accent px-3 py-1 text-sm"
          onClick={() => draft.mutate()}
        >
          Save draft
        </button>
      )}
      {canApprove && (
        <button
          type="button"
          className="ml-2 rounded bg-emerald-700 px-3 py-1 text-sm"
          onClick={() => approve.mutate()}
        >
          Approve & deploy
        </button>
      )}
    </section>
  );
}

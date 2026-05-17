"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";

export default function EvalPage() {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["eval"], queryFn: () => api.evalDatasets() });
  const { data: baselines } = useQuery({ queryKey: ["baselines"], queryFn: () => api.evalBaselines() });
  const { data: runs } = useQuery({ queryKey: ["eval-runs"], queryFn: () => api.evalRuns(), refetchInterval: 5000 });

  const runEval = useMutation({
    mutationFn: () => api.runEval("eval-data/golden"),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["eval-runs"] }),
  });

  return (
    <section className="space-y-4">
      <h2 className="text-xl font-semibold">Eval</h2>
      <Card>
        <button
          type="button"
          className="rounded bg-strata-accent px-3 py-1.5 text-sm text-white disabled:opacity-50"
          disabled={runEval.isPending}
          onClick={() => runEval.mutate()}
        >
          {runEval.isPending ? "Running…" : "Run golden eval"}
        </button>
      </Card>
      <Card>
        <h3 className="mb-2 font-medium">Golden datasets</h3>
        <ul className="list-inside list-disc text-sm">
          {(data?.datasets ?? []).map((d) => (
            <li key={d}>{d}</li>
          ))}
        </ul>
      </Card>
      <Card>
        <h3 className="mb-2 font-medium">Baselines</h3>
        <ul className="list-inside list-disc text-sm">
          {(baselines?.baselines ?? []).map((b) => (
            <li key={b}>{b}</li>
          ))}
        </ul>
      </Card>
      <Card>
        <h3 className="mb-2 font-medium">Recent runs</h3>
        <ul className="text-sm">
          {(runs?.runs ?? []).map((r) => (
            <li key={String(r.run_id)} className="border-b border-strata-border py-1">
              <span className="font-mono">{String(r.run_id).slice(0, 8)}</span> — {String(r.status)}
              {r.aggregated != null && typeof r.aggregated === "object" ? (
                <span className="ml-2 text-slate-400">
                  routing{" "}
                  {Number((r.aggregated as Record<string, number>).routing_accuracy ?? 0).toFixed(3)}
                </span>
              ) : null}
            </li>
          ))}
        </ul>
      </Card>
    </section>
  );
}

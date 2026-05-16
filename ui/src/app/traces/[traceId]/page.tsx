"use client";

import { useQuery } from "@tanstack/react-query";
import { useParams } from "next/navigation";
import { api } from "@/lib/api";
import { TraceTree } from "@/components/TraceTree";
import { SpanTimeline } from "@/components/SpanTimeline";
import { TierBadge } from "@/components/TierBadge";
import { ConfidenceMeter } from "@/components/ConfidenceMeter";
import { CostBreakdown } from "@/components/CostBreakdown";
import { SafetyFlagList } from "@/components/SafetyFlagList";
import { Card } from "@/components/ui/card";

export default function TraceDetailPage() {
  const { traceId } = useParams<{ traceId: string }>();
  const { data } = useQuery({
    queryKey: ["trace", traceId],
    queryFn: () => api.trace(traceId),
    enabled: !!traceId,
  });
  if (!data) return <p className="text-slate-400">Loading trace…</p>;
  const tier = String(data.metadata.tier_used || "");
  const cost = Number(data.metadata.cost_dollars || 0);
  return (
    <section className="space-y-4">
      <h2 className="text-xl font-semibold">Trace {traceId}</h2>
      <Card>
        <p className="text-sm text-slate-400">Input</p>
        <p className="mb-2">{data.input}</p>
        <p className="text-sm text-slate-400">Response</p>
        <p>{data.response}</p>
        <p className="mt-3 flex flex-wrap gap-3">
          <TierBadge tier={tier} />
          <span className="text-sm">{String(data.metadata.latency_ms)}ms</span>
          <span className="text-sm">${cost.toFixed(4)}</span>
        </p>
      </Card>
      <article className="grid gap-4 lg:grid-cols-2">
        <Card>
          <h3 className="mb-2 font-medium">Tier tree</h3>
          <TraceTree nodes={[]} />
        </Card>
        <Card>
          <h3 className="mb-2 font-medium">Spans</h3>
          <SpanTimeline spans={data.spans as { name: string; duration_ms?: number }[]} />
        </Card>
        <Card>
          <ConfidenceMeter value={Number(data.metadata.confidence || 0)} />
        </Card>
        <Card>
          <CostBreakdown items={{ tier: cost }} />
        </Card>
        <Card>
          <SafetyFlagList flags={[]} />
        </Card>
      </article>
    </section>
  );
}

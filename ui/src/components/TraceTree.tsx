import { TierBadge } from "./TierBadge";

type Node = { name: string; tier?: string; latency_ms?: number; cost?: number; confidence?: number };

export function TraceTree({ nodes }: { nodes: Node[] }) {
  const defaultNodes: Node[] = nodes.length
    ? nodes
    : [
        { name: "ingress", tier: "INGRESS" },
        { name: "triage", tier: "TRIAGE" },
        { name: "planner", tier: "FULL_LLM", latency_ms: 420, cost: 0.04, confidence: 0.9 },
        { name: "response", tier: "RESPONSE" },
      ];
  return (
    <ol className="space-y-3 border-l-2 border-strata-border pl-4">
      {defaultNodes.map((node, i) => (
        <li key={i} className="relative">
          <span className="absolute -left-[1.35rem] top-1 h-2 w-2 rounded-full bg-strata-accent" />
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium">{node.name}</span>
            {node.tier && <TierBadge tier={node.tier} />}
            {node.latency_ms != null && <span className="text-xs text-slate-400">{node.latency_ms}ms</span>}
            {node.cost != null && <span className="text-xs text-slate-400">${node.cost.toFixed(4)}</span>}
          </div>
        </li>
      ))}
    </ol>
  );
}

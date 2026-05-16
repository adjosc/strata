"use client";

import { useEffect, useState } from "react";
import { liveSocket } from "@/lib/websocket";
import { TierBadge } from "@/components/TierBadge";
import { Card } from "@/components/ui/card";

export default function LivePage() {
  const [events, setEvents] = useState<Record<string, unknown>[]>([]);
  const [paused, setPaused] = useState(false);
  useEffect(() => {
    liveSocket?.connect("/api/live/metrics");
    const unsub = liveSocket?.subscribe((msg) => {
      const m = msg as { recent?: Record<string, unknown>[] };
      if (m.recent) setEvents((prev) => [...m.recent!.slice().reverse(), ...prev].slice(0, 50));
    });
    return () => {
      unsub?.();
    };
  }, []);
  return (
    <section className="space-y-4">
      <header className="flex items-center justify-between">
        <h2 className="text-xl font-semibold">Live monitoring</h2>
        <button
          type="button"
          className="rounded bg-strata-panel px-3 py-1 text-sm"
          onClick={() => {
            setPaused(!paused);
            if (paused) liveSocket?.resume();
            else liveSocket?.pause();
          }}
        >
          {paused ? "Resume" : "Pause"}
        </button>
      </header>
      <Card>
        <ul className="max-h-[60vh] space-y-2 overflow-y-auto">
          {events.map((e, i) => (
            <li key={i} className="flex flex-wrap gap-2 border-b border-strata-border py-2 text-sm">
              <span>{String(e.timestamp || "").slice(11, 19)}</span>
              <span className="font-mono text-xs">{String(e.trace_id || e.request_id)}</span>
              <TierBadge tier={String(e.tier_used || "")} />
              <span>{String(e.latency_ms)}ms</span>
            </li>
          ))}
        </ul>
      </Card>
    </section>
  );
}

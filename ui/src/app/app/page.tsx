"use client";

import { useCallback, useRef, useState } from "react";
import { TierBadge } from "@/components/TierBadge";
import { Card } from "@/components/ui/card";

type ChatMessage = {
  role: "user" | "assistant";
  content: string;
  tier?: string;
  latencyMs?: number;
  cost?: number;
};

const API_BASE = process.env.NEXT_PUBLIC_STRATA_API_URL || "";

export default function UserChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const sessionId = useRef(`sess-${Date.now()}`);

  const send = useCallback(async () => {
    const text = input.trim();
    if (!text || loading) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", content: text }]);
    setLoading(true);
    const headers: HeadersInit = { "Content-Type": "application/json" };
    const key = typeof window !== "undefined" ? localStorage.getItem("strata_api_key") : null;
    if (key) headers["X-API-Key"] = key;

    try {
      const res = await fetch(`${API_BASE}/api/agent/stream`, {
        method: "POST",
        headers,
        body: JSON.stringify({
          content: text,
          session_id: sessionId.current,
          user_id: "app-user",
        }),
      });
      if (!res.ok) throw new Error(res.statusText);
      const reader = res.body?.getReader();
      const decoder = new TextDecoder();
      let assistant = "";
      let tier: string | undefined;
      let latencyMs: number | undefined;
      let cost: number | undefined;
      if (reader) {
        let buffer = "";
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const parts = buffer.split("\n\n");
          buffer = parts.pop() ?? "";
          for (const part of parts) {
            if (!part.startsWith("data: ")) continue;
            try {
              const evt = JSON.parse(part.slice(6)) as {
                type?: string;
                data?: Record<string, unknown>;
              };
              if (evt.type === "response_completed" && evt.data?.response) {
                const resp = evt.data.response as { content?: string };
                assistant = String(resp.content ?? "");
              }
              if (evt.type === "tier_selected" && evt.data?.tier) {
                tier = String(evt.data.tier);
              }
              if (evt.type === "trace_completed" && evt.data) {
                latencyMs = Number(evt.data.latency_ms ?? 0);
                cost = Number(evt.data.cost_dollars ?? 0);
              }
            } catch {
              /* ignore partial SSE */
            }
          }
        }
      }
      setMessages((m) => [
        ...m,
        { role: "assistant", content: assistant || "(no response)", tier, latencyMs, cost },
      ]);
    } catch (err) {
      setMessages((m) => [
        ...m,
        { role: "assistant", content: `Error: ${err instanceof Error ? err.message : "failed"}` },
      ]);
    } finally {
      setLoading(false);
    }
  }, [input, loading]);

  return (
    <section className="mx-auto flex max-w-2xl flex-col gap-4">
      <Card className="min-h-[320px] space-y-3">
        {messages.length === 0 && (
          <p className="text-sm text-slate-400">Send a message to talk to STRATA (streaming).</p>
        )}
        {messages.map((msg, i) => (
          <div
            key={`${i}-${msg.role}`}
            className={`rounded px-3 py-2 text-sm ${msg.role === "user" ? "bg-slate-800" : "bg-strata-panel"}`}
          >
            <p>{msg.content}</p>
            {msg.tier && (
              <p className="mt-1 flex items-center gap-2 text-xs text-slate-400">
                <TierBadge tier={msg.tier} />
                {msg.latencyMs != null && <span>{msg.latencyMs.toFixed(0)}ms</span>}
                {msg.cost != null && <span>${msg.cost.toFixed(4)}</span>}
              </p>
            )}
          </div>
        ))}
      </Card>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          void send();
        }}
      >
        <input
          className="flex-1 rounded border border-strata-border bg-strata-panel px-3 py-2 text-sm"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask something…"
          disabled={loading}
        />
        <button
          type="submit"
          disabled={loading}
          className="rounded bg-strata-accent px-4 py-2 text-sm text-white disabled:opacity-50"
        >
          {loading ? "…" : "Send"}
        </button>
      </form>
    </section>
  );
}

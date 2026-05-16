"use client";

import { useQuery } from "@tanstack/react-query";

async function fetchWebhooks() {
  const res = await fetch("/api/webhooks");
  if (!res.ok) throw new Error("Failed");
  return res.json();
}

export default function AdminWebhooksPage() {
  const { data } = useQuery({ queryKey: ["webhooks"], queryFn: fetchWebhooks });
  return (
    <section>
      <h3 className="mb-2 font-medium">Webhook subscriptions</h3>
      <pre className="overflow-auto rounded border border-strata-border p-2 text-xs">
        {JSON.stringify(data, null, 2)}
      </pre>
    </section>
  );
}

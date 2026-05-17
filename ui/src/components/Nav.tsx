"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { clsx } from "clsx";

const LINKS = [
  { href: "/", label: "Dashboard" },
  { href: "/app", label: "App" },
  { href: "/performance", label: "Performance" },
  { href: "/traces", label: "Traces" },
  { href: "/metrics", label: "Metrics" },
  { href: "/live", label: "Live" },
  { href: "/cost", label: "Cost" },
  { href: "/drift", label: "Drift" },
  { href: "/eval", label: "Eval" },
  { href: "/shadow", label: "Shadow" },
  { href: "/admin", label: "Admin" },
];

export function Nav() {
  const pathname = usePathname();
  return (
    <nav className="flex flex-wrap gap-1 border-b border-strata-border bg-strata-panel px-4 py-2" aria-label="Main">
      {LINKS.map((l) => (
        <Link
          key={l.href}
          href={l.href}
          className={clsx(
            "rounded px-3 py-1.5 text-sm",
            pathname === l.href || pathname.startsWith(l.href + "/")
              ? "bg-strata-accent text-white"
              : "text-slate-300 hover:bg-slate-800",
          )}
        >
          {l.label}
        </Link>
      ))}
    </nav>
  );
}

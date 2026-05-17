"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { clsx } from "clsx";

const LINKS = [{ href: "/app", label: "Chat" }];

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  return (
    <section>
      <header className="mb-4 flex items-center justify-between">
        <h2 className="text-xl font-semibold">Strata App</h2>
        <Link href="/" className="text-sm text-slate-400 hover:text-white">
          Operator console →
        </Link>
      </header>
      <nav className="mb-4 flex gap-1 border-b border-strata-border pb-2">
        {LINKS.map((l) => (
          <Link
            key={l.href}
            href={l.href}
            className={clsx(
              "rounded px-3 py-1 text-sm",
              pathname === l.href ? "bg-strata-accent text-white" : "text-slate-400",
            )}
          >
            {l.label}
          </Link>
        ))}
      </nav>
      {children}
    </section>
  );
}

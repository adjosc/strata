"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { clsx } from "clsx";
import { useAuth } from "@/lib/auth";
import type { UserRole } from "@/lib/types";

const ADMIN_LINKS = [
  { href: "/admin", label: "Home" },
  { href: "/admin/policies", label: "Policies" },
  { href: "/admin/playbooks", label: "Playbooks" },
  { href: "/admin/playbooks/candidates", label: "Candidates" },
  { href: "/admin/models", label: "Models" },
  { href: "/admin/config", label: "Config" },
  { href: "/admin/tenants", label: "Tenants" },
  { href: "/admin/audit", label: "Audit" },
  { href: "/admin/jobs", label: "Jobs" },
  { href: "/admin/webhooks", label: "Webhooks" },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { auth, setRole, canEdit, canApprove } = useAuth();
  const roles: UserRole[] = ["viewer", "editor", "approver", "admin"];
  return (
    <section>
      <header className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xl font-semibold">Admin</h2>
        <label className="flex items-center gap-2 text-sm">
          Role
          <select
            className="rounded border border-strata-border bg-strata-panel px-2 py-1"
            value={auth.role}
            onChange={(e) => setRole(e.target.value as UserRole)}
          >
            {roles.map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>
        </label>
      </header>
      {!canEdit && pathname !== "/admin" && pathname.startsWith("/admin/") && (
        <p className="mb-2 rounded bg-yellow-950/50 px-2 py-1 text-sm text-yellow-200">Read-only (viewer)</p>
      )}
      {canApprove && (
        <p className="mb-2 text-xs text-slate-500">You can approve and deploy changes.</p>
      )}
      <nav className="mb-4 flex flex-wrap gap-1 border-b border-strata-border pb-2">
        {ADMIN_LINKS.map((l) => (
          <Link
            key={l.href}
            href={l.href}
            className={clsx(
              "rounded px-2 py-1 text-sm",
              pathname === l.href ? "bg-strata-accent text-white" : "text-slate-400 hover:text-white",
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

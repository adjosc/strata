import Link from "next/link";
import { Card } from "@/components/ui/card";

export default function AdminHome() {
  return (
    <article className="grid gap-4 sm:grid-cols-2">
      <Card>
        <h3 className="font-medium">Policies</h3>
        <p className="text-sm text-slate-400">Edit safety constraints with approval workflow.</p>
        <Link href="/admin/policies" className="text-sm">
          Open →
        </Link>
      </Card>
      <Card>
        <h3 className="font-medium">Playbooks</h3>
        <Link href="/admin/playbooks" className="text-sm">
          Open →
        </Link>
      </Card>
      <Card>
        <h3 className="font-medium">Models</h3>
        <Link href="/admin/models" className="text-sm">
          Open →
        </Link>
      </Card>
      <Card>
        <h3 className="font-medium">Config</h3>
        <Link href="/admin/config" className="text-sm">
          Open →
        </Link>
      </Card>
    </article>
  );
}

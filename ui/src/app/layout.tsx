import type { Metadata } from "next";
import "@/styles/globals.css";
import { Nav } from "@/components/Nav";
import { Providers } from "./providers";

export const metadata: Metadata = {
  title: "Strata Dashboard",
  description: "STRATA operator console",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body>
        <Providers>
          <header className="border-b border-strata-border px-4 py-3">
            <h1 className="text-lg font-semibold tracking-tight">Strata</h1>
            <p className="text-xs text-slate-500">Tiered reasoning observability</p>
          </header>
          <Nav />
          <main className="mx-auto max-w-7xl p-4">{children}</main>
        </Providers>
      </body>
    </html>
  );
}

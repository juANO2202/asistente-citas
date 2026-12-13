import type { Metadata } from "next";
import Link from "next/link";

// Las demos pueden llevar datos de un negocio real: nunca deben aparecer en buscadores.
export const metadata: Metadata = {
  title: "Demo · Asistente de citas",
  robots: { index: false, follow: false },
};

export default function DemoLayout({ children }: LayoutProps<"/demo">) {
  return (
    <div className="min-h-dvh bg-surface">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-5 sm:px-8">
          <Link href="/demo" className="tap text-sm font-semibold tracking-tight">
            Asistente de citas
          </Link>
          <p className="rounded-full bg-accent-soft px-3 py-1 text-xs font-medium text-accent">Demo</p>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-5 py-8 sm:px-8">{children}</main>
    </div>
  );
}

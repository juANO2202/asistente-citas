import type { Metadata } from "next";

// El panel muestra datos de clientes reales: nunca debe aparecer en buscadores.
export const metadata: Metadata = {
  title: "Panel · Asistente de citas",
  robots: { index: false, follow: false },
};

export default function PanelLayout({ children }: { children: React.ReactNode }) {
  return <div className="min-h-screen bg-surface">{children}</div>;
}

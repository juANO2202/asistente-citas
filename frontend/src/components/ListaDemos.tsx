"use client";

import { ArrowUpRight } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { obtenerNegocios, type Negocio } from "@/lib/api";

export function ListaDemos() {
  const [negocios, setNegocios] = useState<Negocio[] | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let activo = true;
    obtenerNegocios()
      .then((lista) => activo && setNegocios(lista))
      .catch(() => activo && setError(true));
    return () => {
      activo = false;
    };
  }, []);

  if (error) {
    return (
      <p className="mt-10 rounded-2xl border border-danger/20 bg-danger/5 p-6 text-sm text-danger">
        No se pudo conectar con el servidor. Verifica que esté encendido.
      </p>
    );
  }

  if (!negocios) {
    return (
      <div className="mt-10 grid gap-3 sm:grid-cols-2 lg:grid-cols-3" aria-hidden>
        {[0, 1, 2].map((i) => (
          <div key={i} className="h-32 rounded-2xl border border-line bg-white" />
        ))}
      </div>
    );
  }

  return (
    <ul className="mt-10 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {negocios.map((n, i) => (
        <li key={n.slug} className="msg-in" style={{ animationDelay: `${i * 60}ms` }}>
          <Link
            href={`/demo/${n.slug}`}
            className="press group flex h-full flex-col justify-between rounded-2xl border border-line bg-white p-6 hover:border-ink-3"
          >
            <div>
              <p className="font-mono text-[11px] tracking-widest text-accent uppercase">{n.rubro}</p>
              <h2 className="mt-3 text-lg font-medium tracking-tight">{n.nombre}</h2>
            </div>
            <span className="mt-8 inline-flex items-center gap-1.5 text-sm text-ink-2 transition-colors duration-200 group-hover:text-ink">
              Probar demo
              <ArrowUpRight className="size-4" aria-hidden />
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

"use client";

import { ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { obtenerCitas, obtenerNegocio, type Cita, type Negocio } from "@/lib/api";
import { Agenda } from "./Agenda";
import { Chat } from "./Chat";

type Conexion = "conectando" | "en-linea" | "sin-servidor" | "no-existe";

const ESTADOS: Record<Conexion, { texto: string; color: string }> = {
  conectando: { texto: "Conectando…", color: "bg-ink-3" },
  "en-linea": { texto: "En línea", color: "bg-accent" },
  "sin-servidor": { texto: "Servidor apagado", color: "bg-danger" },
  "no-existe": { texto: "Negocio no encontrado", color: "bg-danger" },
};

/** Ventana de demo de un negocio: chat + agenda en vivo. `alto` controla la altura del cuerpo. */
export function Demo({ slug, alto = "h-[34rem]" }: { slug: string; alto?: string }) {
  const [negocio, setNegocio] = useState<Negocio | null>(null);
  const [citas, setCitas] = useState<Cita[]>([]);
  const [conexion, setConexion] = useState<Conexion>("conectando");

  const recargarCitas = useCallback(async () => {
    try {
      setCitas(await obtenerCitas(slug));
    } catch {
      setConexion("sin-servidor");
    }
  }, [slug]);

  // Carga inicial: el estado solo cambia cuando las promesas se resuelven.
  useEffect(() => {
    let activo = true;
    Promise.all([obtenerNegocio(slug), obtenerCitas(slug)])
      .then(([n, lista]) => {
        if (!activo) return;
        setNegocio(n);
        setCitas(lista);
        setConexion("en-linea");
      })
      .catch((e: Error) => {
        if (activo) setConexion(e.message.includes("404") ? "no-existe" : "sin-servidor");
      });
    return () => {
      activo = false;
    };
  }, [slug]);

  const estado = ESTADOS[conexion];

  return (
    <div className="overflow-hidden rounded-3xl border border-line bg-white shadow-[0_1px_0_rgba(0,0,0,0.02),0_30px_70px_-30px_rgba(10,10,10,0.22)]">
      {/* Barra superior de la ventana */}
      <div className="flex items-center justify-between gap-3 border-b border-line bg-surface/60 px-5 py-3">
        <div className="hidden items-center gap-2 sm:flex" aria-hidden>
          <span className="size-2.5 rounded-full bg-line" />
          <span className="size-2.5 rounded-full bg-line" />
          <span className="size-2.5 rounded-full bg-line" />
        </div>
        <p className="min-w-0 truncate text-xs font-medium text-ink-2">
          {negocio ? `${negocio.nombre} · Asistente virtual` : "Asistente virtual"}
        </p>
        <p className="flex shrink-0 items-center gap-2 text-xs text-ink-2" role="status">
          <span className="relative grid size-2 place-items-center">
            {conexion === "en-linea" && <span className="pulse-ring absolute size-2 rounded-full bg-accent" />}
            <span className={`relative size-2 rounded-full ${estado.color}`} />
          </span>
          {estado.texto}
        </p>
      </div>

      <div className={`grid ${alto} lg:grid-cols-[1.45fr_1fr]`}>
        <div className="min-h-0 border-b border-line lg:border-r lg:border-b-0">
          {negocio ? (
            <Chat
              key={negocio.slug}
              slug={negocio.slug}
              saludo={negocio.saludo}
              sugerencias={negocio.sugerencias}
              onRespuesta={recargarCitas}
            />
          ) : (
            <div className="grid h-full place-items-center px-8 text-center text-sm text-ink-2">
              {conexion === "conectando"
                ? "Cargando asistente…"
                : conexion === "no-existe"
                  ? "No existe una demo con ese nombre."
                  : "No se pudo conectar con el servidor. Verifica que esté encendido."}
            </div>
          )}
        </div>
        <div className="hidden min-h-0 bg-surface/40 lg:block">
          <Agenda citas={citas} />
        </div>
      </div>

      {/* En móvil la agenda baja del chat */}
      <div className="h-72 border-t border-line bg-surface/40 lg:hidden">
        <Agenda citas={citas} />
      </div>

      <p className="flex items-center justify-center gap-2 border-t border-line px-5 py-3 text-xs text-ink-2">
        <ShieldCheck className="size-3.5 shrink-0 text-accent" aria-hidden />
        Demo con datos de ejemplo. No escribas información personal real.
      </p>
    </div>
  );
}

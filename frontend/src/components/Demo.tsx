"use client";

import { ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { obtenerCitas, type Cita } from "@/lib/api";
import { Agenda } from "./Agenda";
import { Chat } from "./Chat";

type Conexion = "conectando" | "en-linea" | "sin-servidor";

export function Demo() {
  const [citas, setCitas] = useState<Cita[]>([]);
  const [conexion, setConexion] = useState<Conexion>("conectando");

  const cargarCitas = useCallback(async () => {
    try {
      setCitas(await obtenerCitas());
      setConexion("en-linea");
    } catch {
      setConexion("sin-servidor");
    }
  }, []);

  // Carga inicial: el estado solo cambia cuando la promesa se resuelve.
  useEffect(() => {
    let activo = true;
    obtenerCitas()
      .then((lista) => {
        if (!activo) return;
        setCitas(lista);
        setConexion("en-linea");
      })
      .catch(() => {
        if (activo) setConexion("sin-servidor");
      });
    return () => {
      activo = false;
    };
  }, []);

  const estado = {
    conectando: { texto: "Conectando…", color: "bg-ink-3" },
    "en-linea": { texto: "En línea", color: "bg-accent" },
    "sin-servidor": { texto: "Servidor apagado", color: "bg-danger" },
  }[conexion];

  return (
    <div className="overflow-hidden rounded-3xl border border-line bg-white shadow-[0_1px_0_rgba(0,0,0,0.02),0_30px_70px_-30px_rgba(10,10,10,0.22)]">
      {/* Barra superior de la ventana */}
      <div className="flex items-center justify-between border-b border-line bg-surface/60 px-5 py-3">
        <div className="flex items-center gap-2" aria-hidden>
          <span className="size-2.5 rounded-full bg-line" />
          <span className="size-2.5 rounded-full bg-line" />
          <span className="size-2.5 rounded-full bg-line" />
        </div>
        <p className="text-xs font-medium text-ink-2">Consultorio Sonrisa · Asistente virtual</p>
        <p className="flex items-center gap-2 text-xs text-ink-2" role="status">
          <span className="relative grid size-2 place-items-center">
            {conexion === "en-linea" && <span className="pulse-ring absolute size-2 rounded-full bg-accent" />}
            <span className={`relative size-2 rounded-full ${estado.color}`} />
          </span>
          {estado.texto}
        </p>
      </div>

      <div className="grid h-[34rem] lg:grid-cols-[1.45fr_1fr]">
        <div className="min-h-0 border-b border-line lg:border-r lg:border-b-0">
          <Chat onRespuesta={cargarCitas} />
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
        <ShieldCheck className="size-3.5 text-accent" aria-hidden />
        Demo con datos de ejemplo. No escribas información personal real.
      </p>
    </div>
  );
}

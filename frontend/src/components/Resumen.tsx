"use client";

import { Inbox, MessageCircle } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { ErrorApi, resumenDelPanel, type ResumenPanel } from "@/lib/api";

const CADA_MS = 30_000;

function Cifra({ valor, titulo, nota, destacada }: { valor: number; titulo: string; nota?: string; destacada?: boolean }) {
  return (
    <div className="rounded-2xl border border-line bg-white p-5">
      <p className={`font-mono text-3xl font-medium tabular-nums ${destacada && valor > 0 ? "text-accent" : ""}`}>{valor}</p>
      <p className="mt-1 text-sm font-medium">{titulo}</p>
      {nota && <p className="mt-0.5 text-xs text-ink-3">{nota}</p>}
    </div>
  );
}

function Bloque({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section className="mb-8">
      <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-ink-3">{titulo}</h2>
      {children}
    </section>
  );
}

export function Resumen({ alSalir }: { alSalir: () => void }) {
  const [datos, setDatos] = useState<ResumenPanel | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let activo = true;
    const pedir = () =>
      resumenDelPanel().then(
        (d) => {
          if (!activo) return;
          setDatos(d);
          setError(false);
        },
        (err: unknown) => {
          if (!activo) return;
          if (err instanceof ErrorApi && err.estado === 401) alSalir();
          else setError(true);
        },
      );
    void pedir();
    const intervalo = setInterval(pedir, CADA_MS);
    return () => {
      activo = false;
      clearInterval(intervalo);
    };
  }, [alSalir]);

  if (error && !datos) {
    return <p className="px-5 py-16 text-center text-sm text-danger">No se pudo cargar el resumen.</p>;
  }
  if (!datos) return <p className="px-5 py-16 text-center text-sm text-ink-2">Cargando…</p>;

  const { citas, conversaciones: conv } = datos;
  const maximo = Math.max(1, ...citas.por_dia.map((d) => d.total));
  const porcentajeIA = conv.este_mes > 0 ? Math.round((conv.resueltas_solo_por_el_asistente / conv.este_mes) * 100) : null;
  const mes = new Date().toLocaleDateString("es", { month: "long" });

  return (
    <main className="mx-auto max-w-5xl px-5 py-8 sm:px-8">
      <h1 className="mb-6 text-xl font-semibold tracking-tight">Resumen</h1>

      <Bloque titulo="Citas">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Cifra valor={citas.por_confirmar} titulo="Por confirmar" nota="de hoy en adelante" destacada />
          <Cifra valor={citas.proximos_7_dias} titulo="Próximos 7 días" />
          <Cifra valor={citas.este_mes} titulo={`En ${mes}`} nota="sin contar canceladas" />
          <Cifra valor={citas.canceladas_este_mes} titulo="Canceladas" nota={`en ${mes}`} />
        </div>

        <div className="mt-3 rounded-2xl border border-line bg-white p-5">
          <p className="mb-4 text-sm font-medium">Citas de los próximos 7 días</p>
          <ol className="flex h-32 items-end gap-2 sm:gap-4" aria-label="Citas por día">
            {citas.por_dia.map((d) => {
              const dia = new Date(`${d.fecha}T00:00`);
              return (
                <li key={d.fecha} className="flex h-full min-w-0 flex-1 flex-col items-center justify-end gap-1.5">
                  <span className="font-mono text-xs tabular-nums text-ink-2">{d.total}</span>
                  <span
                    className={`w-full max-w-10 rounded-t-md ${d.total > 0 ? "bg-accent" : "bg-line"}`}
                    style={{ height: `${Math.max(4, (d.total / maximo) * 72)}%` }}
                  />
                  <span className="text-[11px] uppercase text-ink-3">
                    {dia.toLocaleDateString("es", { weekday: "short" }).replace(".", "")} {dia.getDate()}
                  </span>
                </li>
              );
            })}
          </ol>
        </div>
      </Bloque>

      <Bloque titulo="Conversaciones del asistente">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Cifra valor={conv.este_mes} titulo={`En ${mes}`} nota="chats iniciados" />
          <Cifra
            valor={conv.resueltas_solo_por_el_asistente}
            titulo="Resueltas por el asistente"
            nota={porcentajeIA === null ? undefined : `${porcentajeIA}% de las del mes`}
          />
          <Cifra valor={conv.derivadas_este_mes} titulo="Derivadas al personal" />
          <Cifra valor={conv.en_espera} titulo="Esperando respuesta" nota="ahora mismo" destacada />
        </div>
        <p className="mt-3 flex items-start gap-2 text-xs text-ink-3">
          <MessageCircle className="mt-0.5 size-3.5 shrink-0" aria-hidden />
          Una conversación cuenta como derivada si en algún momento pidió hablar con una persona.
        </p>
        {conv.este_mes === 0 && (
          <p className="mt-6 flex items-center justify-center gap-2 text-sm text-ink-3">
            <Inbox className="size-4" aria-hidden />
            Aún no hay conversaciones este mes.
          </p>
        )}
      </Bloque>
    </main>
  );
}

"use client";

import { ArrowLeft, CheckCheck, Inbox, MessageCircle, Send, UserRound } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import {
  ErrorApi,
  conversacionesDelPanel,
  resolverConversacion,
  reabrirConPlantilla,
  responderConversacion,
  verConversacion,
  type ConversacionDetalle,
  type ConversacionResumen,
} from "@/lib/api";
import { Texto } from "./Chat";

// La lista y la conversación abierta se refrescan solas: así se ve cuando el cliente escribe.
const LISTA_CADA_MS = 10_000;
const DETALLE_CADA_MS = 5_000;

/** Quién escribe: en WhatsApp, su nombre de perfil y su número; en la web, solo "Cliente". */
function etiquetaCliente(c: { canal: "web" | "whatsapp"; contacto: string | null; contacto_nombre: string | null }) {
  if (c.canal !== "whatsapp" || !c.contacto) return "Cliente";
  return ["WhatsApp", c.contacto_nombre, `+${c.contacto}`].filter(Boolean).join(" · ");
}

function hace(iso: string | null): string {
  if (!iso) return "";
  const minutos = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60_000));
  if (minutos < 1) return "ahora";
  if (minutos < 60) return `hace ${minutos} min`;
  const horas = Math.round(minutos / 60);
  if (horas < 24) return `hace ${horas} h`;
  return `hace ${Math.round(horas / 24)} d`;
}

const hora = (iso: string) => new Date(iso).toLocaleTimeString("es", { hour: "2-digit", minute: "2-digit" });

type Props = { alSalir: () => void };

export function Bandeja({ alSalir }: Props) {
  const [filtro, setFiltro] = useState<"derivada" | "resuelta">("derivada");
  const [lista, setLista] = useState<ConversacionResumen[] | null>(null);
  const [abierta, setAbierta] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let activo = true;
    const pedir = () =>
      conversacionesDelPanel(filtro).then(
        (l) => {
          if (activo) setLista(l);
        },
        (err: unknown) => {
          if (activo && err instanceof ErrorApi && err.estado === 401) alSalir();
        },
      );
    void pedir();
    const intervalo = setInterval(pedir, LISTA_CADA_MS);
    return () => {
      activo = false;
      clearInterval(intervalo);
    };
  }, [filtro, version, alSalir]);

  // Cambiar de filtro descarta la lista anterior para no mostrar datos del filtro viejo.
  const visibles = lista?.filter((c) => c.estado === filtro) ?? null;

  return (
    <main className="mx-auto max-w-5xl px-5 py-8 sm:px-8">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Conversaciones</h1>
          <p className="text-sm text-ink-2">
            {visibles === null
              ? "Cargando…"
              : filtro === "derivada"
                ? visibles.length === 0
                  ? "Nadie está esperando una respuesta"
                  : `${visibles.length} ${visibles.length === 1 ? "persona espera" : "personas esperan"} una respuesta`
                : "Conversaciones que ya cerraste"}
          </p>
        </div>
        <div role="tablist" aria-label="Filtro" className="flex rounded-full border border-line bg-white p-0.5 text-sm">
          {(["derivada", "resuelta"] as const).map((f) => (
            <button
              key={f}
              type="button"
              role="tab"
              aria-selected={filtro === f}
              onClick={() => {
                setFiltro(f);
                setLista(null);
                setAbierta(null);
              }}
              className={`cursor-pointer rounded-full px-3.5 py-1.5 transition-colors duration-200 ${
                filtro === f ? "bg-ink text-white" : "text-ink-2 hover:text-ink"
              }`}
            >
              {f === "derivada" ? "En espera" : "Resueltas"}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <ul className={`space-y-2 ${abierta ? "hidden lg:block" : ""}`}>
          {visibles?.length === 0 && (
            <li className="rounded-2xl border border-line bg-white px-5 py-10 text-center text-sm text-ink-2">
              <Inbox className="mx-auto mb-2 size-5 text-ink-3" aria-hidden />
              {filtro === "derivada"
                ? "Cuando el asistente derive una conversación, aparecerá aquí."
                : "Aún no has resuelto ninguna conversación."}
            </li>
          )}
          {visibles?.map((c) => (
            <li key={c.id}>
              <button
                type="button"
                onClick={() => setAbierta(c.id)}
                aria-current={abierta === c.id}
                className={`block w-full cursor-pointer rounded-2xl border bg-white p-4 text-left transition-colors duration-200 hover:border-ink-3 ${
                  abierta === c.id ? "border-accent" : "border-line"
                }`}
              >
                <div className="flex items-center justify-between gap-2 text-[11px] text-ink-3">
                  <span className="flex min-w-0 items-center gap-1 font-medium text-accent">
                    {c.canal === "whatsapp" ? (
                      <MessageCircle className="size-3 shrink-0" aria-hidden />
                    ) : (
                      <UserRound className="size-3 shrink-0" aria-hidden />
                    )}
                    <span className="truncate">{etiquetaCliente(c)}</span>
                  </span>
                  <span className="shrink-0">{hace(filtro === "derivada" ? c.derivada_en : c.resuelta_en)}</span>
                </div>
                {c.motivo && <p className="mt-1.5 line-clamp-2 text-sm font-medium">{c.motivo}</p>}
                <p className="mt-1 line-clamp-2 text-xs text-ink-2">{c.vista_previa}</p>
              </button>
            </li>
          ))}
        </ul>

        {abierta ? (
          <Conversacion
            key={abierta}
            id={abierta}
            alCerrar={() => setAbierta(null)}
            alCambiar={() => setVersion((v) => v + 1)}
            alSalir={alSalir}
          />
        ) : (
          <div className="hidden min-h-64 place-items-center rounded-2xl border border-dashed border-line text-sm text-ink-3 lg:grid">
            Elige una conversación para leerla
          </div>
        )}
      </div>
    </main>
  );
}

function Conversacion({
  id,
  alCerrar,
  alCambiar,
  alSalir,
}: {
  id: string;
  alCerrar: () => void;
  alCambiar: () => void;
  alSalir: () => void;
}) {
  const [detalle, setDetalle] = useState<ConversacionDetalle | null>(null);
  const [version, setVersion] = useState(0);
  const [texto, setTexto] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const listaRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let activo = true;
    const pedir = () =>
      verConversacion(id).then(
        (d) => {
          if (activo) setDetalle(d);
        },
        (err: unknown) => {
          if (!activo) return;
          if (err instanceof ErrorApi && err.estado === 401) alSalir();
          else setError("No se pudo cargar la conversación.");
        },
      );
    void pedir();
    const intervalo = setInterval(pedir, DETALLE_CADA_MS);
    return () => {
      activo = false;
      clearInterval(intervalo);
    };
  }, [id, version, alSalir]);

  const total = detalle?.mensajes.length ?? 0;
  useEffect(() => {
    const lista = listaRef.current;
    if (lista) lista.scrollTo({ top: lista.scrollHeight, behavior: "smooth" });
  }, [total]);

  async function aplicar(accion: () => Promise<unknown>, alTerminar?: () => void) {
    setError(null);
    setEnviando(true);
    try {
      await accion();
      alTerminar?.();
    } catch (err) {
      if (err instanceof ErrorApi && err.estado === 401) return alSalir();
      setError(err instanceof ErrorApi ? err.message : "No se pudo completar la acción.");
    } finally {
      setEnviando(false);
      setVersion((v) => v + 1);
      alCambiar();
    }
  }

  function enviar(e?: FormEvent) {
    e?.preventDefault();
    const limpio = texto.trim();
    if (!limpio || enviando) return;
    void aplicar(() => responderConversacion(id, limpio), () => setTexto(""));
  }

  function alTeclear(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      enviar();
    }
  }

  if (detalle === null || detalle.id !== id) {
    return (
      <section className="grid min-h-64 place-items-center rounded-2xl border border-line bg-white text-sm text-ink-2">
        {error ?? "Cargando…"}
      </section>
    );
  }

  const abierta = detalle.estado === "derivada";
  // En WhatsApp, pasadas 24 h del último mensaje del cliente solo se le puede escribir con la plantilla.
  const ventanaCerrada = detalle.canal === "whatsapp" && detalle.ventana_abierta === false;
  const yaReabierta = detalle.mensajes.some((m) => m.rol === "persona" && m.texto.startsWith("Mensaje de reapertura enviado"));

  return (
    <section className="flex max-h-[calc(100dvh-10rem)] min-h-[24rem] flex-col rounded-2xl border border-line bg-white">
      <header className="flex items-start justify-between gap-3 border-b border-line p-4">
        <div className="min-w-0">
          <button
            type="button"
            onClick={alCerrar}
            className="mb-2 inline-flex cursor-pointer items-center gap-1 text-xs text-ink-2 hover:text-ink lg:hidden"
          >
            <ArrowLeft className="size-3.5" aria-hidden />
            Volver
          </button>
          <p className="text-sm font-medium">{detalle.motivo ?? "Conversación"}</p>
          <p className="text-xs text-ink-3">
            {abierta ? `Esperando ${hace(detalle.derivada_en)}` : `Resuelta ${hace(detalle.resuelta_en)}`}
          </p>
          {detalle.canal === "whatsapp" && (
            <p className="mt-1 text-xs text-ink-2">
              {etiquetaCliente(detalle)}
              {abierta && ". Tu respuesta le llega por WhatsApp, y solo se puede enviar hasta 24 horas después de su último mensaje."}
            </p>
          )}
        </div>
        {abierta && (
          <button
            type="button"
            disabled={enviando}
            onClick={() => void aplicar(() => resolverConversacion(id))}
            className="press inline-flex shrink-0 cursor-pointer items-center gap-1.5 rounded-full border border-line px-3.5 py-1.5 text-sm text-ink-2 hover:border-accent hover:text-accent disabled:cursor-not-allowed disabled:opacity-50"
          >
            <CheckCheck className="size-4" aria-hidden />
            Resolver
          </button>
        )}
      </header>

      <div ref={listaRef} className="scroll-thin flex-1 space-y-3 overflow-y-auto overscroll-contain p-4">
        {detalle.mensajes.map((m) => {
          const mio = m.rol === "persona";
          return (
            <div key={m.orden} className={`flex ${mio ? "justify-end" : "justify-start"}`}>
              <div className="max-w-[85%]">
                <p className={`mb-1 text-[11px] text-ink-3 ${mio ? "text-right" : ""}`}>
                  {m.rol === "usuario" ? "Cliente" : m.rol === "asistente" ? "Asistente" : (m.autor ?? "Personal")} ·{" "}
                  {hora(m.creado_en)}
                </p>
                <p
                  className={`whitespace-pre-wrap rounded-2xl px-4 py-2.5 text-[15px] leading-relaxed ${
                    mio
                      ? "rounded-br-md bg-accent text-white"
                      : m.rol === "asistente"
                        ? "rounded-bl-md border border-line bg-surface text-ink-2"
                        : "rounded-bl-md border border-line bg-white text-ink"
                  }`}
                >
                  {m.rol === "asistente" ? <Texto texto={m.texto} /> : m.texto}
                </p>
              </div>
            </div>
          );
        })}
      </div>

      <div className="border-t border-line p-3">
        {error && (
          <p role="alert" className="mb-2 rounded-xl border border-danger/20 bg-danger/5 px-3 py-2 text-sm text-danger">
            {error}
          </p>
        )}
        {abierta && ventanaCerrada ? (
          <div className="rounded-2xl border border-line bg-surface p-4 text-sm">
            <p className="text-ink-2">
              Pasaron más de 24 horas desde el último mensaje del cliente, y WhatsApp solo deja escribirle con un mensaje de
              plantilla.
            </p>
            {detalle.plantilla_disponible ? (
              <button
                type="button"
                disabled={enviando}
                onClick={() => void aplicar(() => reabrirConPlantilla(id))}
                className="press mt-3 inline-flex min-h-11 cursor-pointer items-center justify-center gap-2 rounded-full bg-accent px-5 text-sm font-medium text-white hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-line disabled:text-ink-3"
              >
                <MessageCircle className="size-4" aria-hidden />
                {enviando ? "Enviando…" : "Enviar mensaje de reapertura"}
              </button>
            ) : (
              <p className="mt-2 text-ink-3">
                {yaReabierta
                  ? "Ya le enviaste el mensaje de reapertura. Podrás escribirle aquí cuando responda."
                  : "No hay una plantilla de reapertura configurada. Pídele al administrador que la configure."}
              </p>
            )}
          </div>
        ) : abierta ? (
          <form onSubmit={enviar} className="flex items-end gap-2">
            <label htmlFor="respuesta" className="sr-only">
              Tu respuesta al cliente
            </label>
            <textarea
              id="respuesta"
              rows={1}
              value={texto}
              onChange={(e) => setTexto(e.target.value)}
              onKeyDown={alTeclear}
              placeholder="Escribe tu respuesta al cliente…"
              maxLength={1000}
              className="max-h-28 min-h-11 flex-1 resize-none rounded-2xl border border-line bg-white px-4 py-2.5 text-[15px] [field-sizing:content] placeholder:text-ink-3 transition-colors duration-200 hover:border-ink-3 focus:border-accent focus:outline-none"
            />
            <button
              type="submit"
              disabled={enviando || !texto.trim()}
              aria-label="Enviar respuesta"
              className="press grid size-11 shrink-0 cursor-pointer place-items-center rounded-full bg-accent text-white hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-line disabled:text-ink-3"
            >
              <Send className="size-4" aria-hidden />
            </button>
          </form>
        ) : (
          <p className="px-1 py-2 text-center text-sm text-ink-3">
            Esta conversación está resuelta. Si el cliente vuelve a escribir, la atiende el asistente.
          </p>
        )}
      </div>
    </section>
  );
}

"use client";

import { ArrowUp, UserRound } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { enviarMensaje, obtenerNovedades } from "@/lib/api";

type Mensaje = { id: number; rol: "usuario" | "asistente" | "persona"; texto: string; error?: boolean };

// Cada cuánto se pregunta si el personal respondió, mientras la conversación está con una persona.
const CADA_MS = 4000;

/** Convierte **negrita** del modelo en <strong>, sin HTML arbitrario. */
export function Texto({ texto }: { texto: string }) {
  const partes = texto.split(/(\*\*[^*]+\*\*)/g);
  return (
    <>
      {partes.map((p, i) =>
        p.startsWith("**") && p.endsWith("**") ? (
          <strong key={i} className="font-semibold">
            {p.slice(2, -2)}
          </strong>
        ) : (
          <span key={i}>{p}</span>
        ),
      )}
    </>
  );
}

type ChatProps = {
  slug: string;
  saludo: string;
  sugerencias: string[];
  onRespuesta?: () => void;
};

/** Un chat por negocio: el padre lo remonta (key) al cambiar de negocio. */
export function Chat({ slug, saludo, sugerencias, onRespuesta }: ChatProps) {
  const [mensajes, setMensajes] = useState<Mensaje[]>([{ id: 0, rol: "asistente", texto: saludo }]);
  const [entrada, setEntrada] = useState("");
  const [cargando, setCargando] = useState(false);
  const [sesionId, setSesionId] = useState<string | null>(null);
  const [derivada, setDerivada] = useState(false);
  const [atendida, setAtendida] = useState(false);
  const siguienteId = useRef(1);
  // Último mensaje del personal que ya se mostró: el servidor solo manda lo posterior.
  const vistoHasta = useRef(-1);
  const listaRef = useRef<HTMLDivElement>(null);
  const campoRef = useRef<HTMLTextAreaElement>(null);

  // Desplaza solo la lista del chat, nunca la página.
  useEffect(() => {
    const lista = listaRef.current;
    if (lista) lista.scrollTo({ top: lista.scrollHeight, behavior: "smooth" });
  }, [mensajes, cargando]);

  function agregar(rol: Mensaje["rol"], texto: string, error = false) {
    setMensajes((m) => [...m, { id: siguienteId.current++, rol, texto, error }]);
  }

  // Con la conversación en manos de una persona, se consulta si ya respondió.
  useEffect(() => {
    if (!derivada || !sesionId) return;
    let activo = true;
    const consultar = () => {
      if (document.hidden) return;
      obtenerNovedades(slug, sesionId, vistoHasta.current).then(
        (n) => {
          if (!activo) return;
          vistoHasta.current = n.hasta;
          if (n.mensajes.length > 0) {
            setAtendida(true);
            setMensajes((m) => [
              ...m,
              ...n.mensajes.map((x) => ({ id: siguienteId.current++, rol: "persona" as const, texto: x.texto })),
            ]);
          }
          if (n.estado === "resuelta") {
            setDerivada(false);
            setAtendida(false);
            setMensajes((m) => [
              ...m,
              {
                id: siguienteId.current++,
                rol: "asistente",
                texto: "El personal dio por resuelta tu consulta. Si necesitas algo más, escríbeme.",
              },
            ]);
          }
        },
        () => {}, // un fallo de red puntual no debe molestar: se vuelve a intentar en el siguiente turno
      );
    };
    const intervalo = setInterval(consultar, CADA_MS);
    return () => {
      activo = false;
      clearInterval(intervalo);
    };
  }, [derivada, sesionId, slug]);

  async function enviar(texto: string) {
    const limpio = texto.trim();
    if (!limpio || cargando) return;
    agregar("usuario", limpio);
    setEntrada("");
    setCargando(true);
    try {
      const r = await enviarMensaje(slug, limpio, sesionId);
      setSesionId(r.sesion_id);
      setDerivada(r.derivada);
      if (r.respuesta) agregar("asistente", r.respuesta);
      onRespuesta?.();
    } catch {
      agregar(
        "asistente",
        "No pude conectarme con el asistente. Verifica que el servidor esté encendido e inténtalo de nuevo.",
        true,
      );
    } finally {
      setCargando(false);
      campoRef.current?.focus();
    }
  }

  function alEnviar(e: FormEvent) {
    e.preventDefault();
    void enviar(entrada);
  }

  function alTeclear(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void enviar(entrada);
    }
  }

  const soloSaludo = mensajes.length === 1;

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div
        ref={listaRef}
        role="log"
        aria-live="polite"
        aria-label="Conversación con el asistente"
        className="scroll-thin flex-1 space-y-3 overflow-y-auto overscroll-contain px-4 py-5 sm:px-6"
      >
        {mensajes.map((m) => (
          <div key={m.id} className={`msg-in flex ${m.rol === "usuario" ? "justify-end" : "justify-start"}`}>
            <div className="max-w-[85%]">
              {m.rol === "persona" && (
                <p className="mb-1 ml-1 flex items-center gap-1 text-[11px] font-medium text-accent">
                  <UserRound className="size-3" aria-hidden />
                  Personal del negocio
                </p>
              )}
              <p
                className={`whitespace-pre-wrap rounded-2xl px-4 py-2.5 text-[15px] leading-relaxed ${
                  m.rol === "usuario"
                    ? "rounded-br-md bg-ink text-white"
                    : m.rol === "persona"
                      ? "rounded-bl-md border border-accent/25 bg-accent-soft text-ink"
                      : m.error
                        ? "rounded-bl-md border border-danger/20 bg-danger/5 text-danger"
                        : "rounded-bl-md border border-line bg-surface text-ink"
                }`}
              >
                <Texto texto={m.texto} />
              </p>
            </div>
          </div>
        ))}

        {cargando && (
          <div className="msg-in flex justify-start" aria-label="El asistente está escribiendo">
            <div className="flex items-center gap-1.5 rounded-2xl rounded-bl-md border border-line bg-surface px-4 py-3.5">
              <span className="dot size-1.5 rounded-full bg-ink-2" />
              <span className="dot size-1.5 rounded-full bg-ink-2" />
              <span className="dot size-1.5 rounded-full bg-ink-2" />
            </div>
          </div>
        )}
      </div>

      <div className="border-t border-line p-3 sm:p-4">
        {derivada && (
          <p
            role="status"
            className="mb-3 flex items-center gap-2 rounded-xl border border-line bg-surface px-3.5 py-2.5 text-sm text-ink-2"
          >
            <UserRound className="size-4 shrink-0 text-accent" aria-hidden />
            {atendida
              ? "Estás hablando con el personal del negocio."
              : "Tu conversación está con el personal del negocio. Te responderán aquí mismo."}
          </p>
        )}
        {soloSaludo && (
          <div className="mb-3 flex flex-wrap gap-2">
            {sugerencias.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => void enviar(s)}
                className="press cursor-pointer rounded-full border border-line bg-white px-3.5 py-1.5 text-sm text-ink-2 hover:border-ink-3 hover:text-ink"
              >
                {s}
              </button>
            ))}
          </div>
        )}

        <form onSubmit={alEnviar} className="flex items-end gap-2">
          <label htmlFor="mensaje" className="sr-only">
            Escribe tu mensaje
          </label>
          <textarea
            id="mensaje"
            ref={campoRef}
            rows={1}
            value={entrada}
            onChange={(e) => setEntrada(e.target.value)}
            onKeyDown={alTeclear}
            placeholder="Escribe tu mensaje…"
            className="max-h-28 min-h-11 flex-1 resize-none rounded-2xl border border-line bg-white px-4 py-2.5 text-[15px] [field-sizing:content] placeholder:text-ink-3 transition-colors duration-200 hover:border-ink-3 focus:border-accent focus:outline-none"
          />
          <button
            type="submit"
            disabled={cargando || !entrada.trim()}
            aria-label="Enviar mensaje"
            className="press grid size-11 shrink-0 cursor-pointer place-items-center rounded-full bg-accent text-white hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-line disabled:text-ink-3"
          >
            <ArrowUp className="size-5" strokeWidth={2.25} aria-hidden />
          </button>
        </form>
      </div>
    </div>
  );
}

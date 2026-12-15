"use client";

import { X } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { cambiarMiClave, CLAVE_MIN, ErrorApi } from "@/lib/api";

const campo =
  "h-11 w-full rounded-xl border border-line bg-white px-4 text-[15px] transition-colors duration-200 placeholder:text-ink-3 hover:border-ink-3 focus:border-accent focus:outline-none";

/** Cada persona cambia su propia clave. Las demás sesiones suyas se cierran; esta sigue abierta. */
export function CambiarClave({ alCerrar, alSalir }: { alCerrar: () => void; alSalir: () => void }) {
  const [actual, setActual] = useState("");
  const [nueva, setNueva] = useState("");
  const [repetida, setRepetida] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [listo, setListo] = useState(false);
  const primero = useRef<HTMLInputElement>(null);

  useEffect(() => {
    primero.current?.focus();
    const cerrarConEscape = (e: KeyboardEvent) => e.key === "Escape" && alCerrar();
    window.addEventListener("keydown", cerrarConEscape);
    return () => window.removeEventListener("keydown", cerrarConEscape);
  }, [alCerrar]);

  const distintas = nueva !== "" && repetida !== "" && nueva !== repetida;
  const valido = actual !== "" && nueva.length >= CLAVE_MIN && nueva === repetida;

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setEnviando(true);
    setError(null);
    try {
      await cambiarMiClave(actual, nueva);
      setListo(true);
    } catch (err) {
      if (err instanceof ErrorApi && err.estado === 401) alSalir();
      setError(err instanceof ErrorApi ? err.message : "No se pudo cambiar la clave.");
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 grid place-items-end bg-black/30 sm:place-items-center" onClick={alCerrar}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="titulo-clave"
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-sm rounded-t-3xl bg-white p-6 pb-[max(1.5rem,env(safe-area-inset-bottom))] sm:rounded-3xl"
      >
        <div className="flex items-center justify-between">
          <h2 id="titulo-clave" className="text-base font-semibold">
            Cambiar mi clave
          </h2>
          <button type="button" aria-label="Cerrar" onClick={alCerrar} className="press grid size-11 cursor-pointer place-items-center rounded-full text-ink-2 hover:text-ink">
            <X className="size-5" aria-hidden />
          </button>
        </div>

        {listo ? (
          <>
            <p role="status" className="mt-4 rounded-xl border border-accent/20 bg-accent/5 px-3.5 py-2.5 text-sm text-accent">
              Listo. Tu clave cambió y se cerraron tus otras sesiones abiertas.
            </p>
            <button type="button" onClick={alCerrar} className="press mt-4 h-11 w-full cursor-pointer rounded-full bg-accent text-sm font-medium text-white hover:bg-accent-hover">
              Cerrar
            </button>
          </>
        ) : (
          <form onSubmit={(e) => void enviar(e)} className="mt-4 space-y-3">
            <div>
              <label htmlFor="clave-actual" className="mb-1 block text-xs text-ink-2">
                Clave actual
              </label>
              <input ref={primero} id="clave-actual" type="password" autoComplete="current-password" className={campo} maxLength={200} value={actual} onChange={(e) => setActual(e.target.value)} />
            </div>
            <div>
              <label htmlFor="clave-nueva" className="mb-1 block text-xs text-ink-2">
                Clave nueva (mínimo {CLAVE_MIN} caracteres)
              </label>
              <input id="clave-nueva" type="password" autoComplete="new-password" className={campo} maxLength={200} value={nueva} onChange={(e) => setNueva(e.target.value)} />
            </div>
            <div>
              <label htmlFor="clave-repetida" className="mb-1 block text-xs text-ink-2">
                Repite la clave nueva
              </label>
              <input id="clave-repetida" type="password" autoComplete="new-password" className={campo} maxLength={200} value={repetida} onChange={(e) => setRepetida(e.target.value)} />
              {distintas && <p className="mt-1 text-xs text-danger">No coinciden.</p>}
            </div>
            {error && (
              <p role="alert" className="rounded-xl border border-danger/20 bg-danger/5 px-3.5 py-2.5 text-sm text-danger">
                {error}
              </p>
            )}
            <button
              type="submit"
              disabled={!valido || enviando}
              className="press h-11 w-full cursor-pointer rounded-full bg-accent text-sm font-medium text-white hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-line disabled:text-ink-3"
            >
              {enviando ? "Cambiando…" : "Cambiar clave"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}

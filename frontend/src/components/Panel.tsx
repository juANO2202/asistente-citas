"use client";

import { Check, KeyRound, LogOut, Phone, RotateCcw, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import {
  ErrorApi,
  cambiarEstadoCita,
  cerrarSesion,
  citasDelPanel,
  conversacionesDelPanel,
  iniciarSesion,
  obtenerNegocio,
  quienSoy,
  type CitaPanel,
  type EstadoCitaPanel,
  type Usuario,
} from "@/lib/api";
import { formatearFecha } from "./Agenda";
import { Bandeja } from "./Bandeja";
import { CambiarClave } from "./CambiarClave";
import { Equipo } from "./Equipo";
import { NegocioForm } from "./NegocioForm";
import { Resumen } from "./Resumen";

const ETIQUETAS: Record<EstadoCitaPanel, { texto: string; clases: string }> = {
  por_confirmar: { texto: "Por confirmar", clases: "border border-line bg-surface text-ink-2" },
  confirmada: { texto: "Confirmada", clases: "bg-accent-soft text-accent" },
  cancelada: { texto: "Cancelada", clases: "bg-danger/10 text-danger" },
};

const campo =
  "h-11 w-full rounded-xl border border-line bg-white px-4 text-[15px] transition-colors duration-200 hover:border-ink-3 focus:border-accent focus:outline-none";

function Acceso({ alEntrar }: { alEntrar: (u: Usuario) => void }) {
  const [email, setEmail] = useState("");
  const [clave, setClave] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setEnviando(true);
    try {
      alEntrar(await iniciarSesion(email, clave));
    } catch (err) {
      setClave("");
      setError(
        err instanceof ErrorApi && err.estado === 401
          ? err.message
          : "No se pudo conectar con el servidor. Inténtalo de nuevo.",
      );
    } finally {
      setEnviando(false);
    }
  }

  return (
    <main className="grid min-h-dvh place-items-center px-5">
      <form onSubmit={enviar} className="w-full max-w-sm space-y-4 rounded-3xl border border-line bg-white p-7">
        <div>
          <h1 className="text-lg font-semibold tracking-tight">Panel del negocio</h1>
          <p className="mt-1 text-sm text-ink-2">Inicia sesión para ver las citas y atender las conversaciones.</p>
        </div>
        <div className="space-y-1.5">
          <label htmlFor="email" className="text-sm font-medium">
            Correo
          </label>
          <input
            id="email"
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className={campo}
          />
        </div>
        <div className="space-y-1.5">
          <label htmlFor="clave" className="text-sm font-medium">
            Clave
          </label>
          <input
            id="clave"
            type="password"
            autoComplete="current-password"
            required
            value={clave}
            onChange={(e) => setClave(e.target.value)}
            className={campo}
          />
        </div>
        {error && (
          <p role="alert" className="rounded-xl border border-danger/20 bg-danger/5 px-3.5 py-2.5 text-sm text-danger">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={enviando || !email || !clave}
          className="press h-11 w-full cursor-pointer rounded-full bg-accent text-sm font-medium text-white hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-line disabled:text-ink-3"
        >
          {enviando ? "Entrando…" : "Entrar"}
        </button>
      </form>
    </main>
  );
}

function Citas({ alSalir }: { alSalir: () => void }) {
  const [citas, setCitas] = useState<CitaPanel[] | null>(null);
  const [verCanceladas, setVerCanceladas] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);

  // Cada cambio de `version` vuelve a pedir la lista (tras confirmar, cancelar o reactivar).
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let activo = true;
    citasDelPanel(verCanceladas).then(
      (lista) => {
        if (activo) setCitas(lista);
      },
      (err: unknown) => {
        if (!activo) return;
        if (err instanceof ErrorApi && err.estado === 401) alSalir();
        else setAviso("No se pudieron cargar las citas.");
      },
    );
    return () => {
      activo = false;
    };
  }, [verCanceladas, version, alSalir]);

  async function cambiar(id: number, estado: EstadoCitaPanel) {
    setAviso(null);
    try {
      await cambiarEstadoCita(id, estado);
    } catch (err) {
      if (err instanceof ErrorApi && err.estado === 401) return alSalir();
      setAviso(err instanceof ErrorApi ? err.message : "No se pudo cambiar el estado.");
    }
    setVersion((v) => v + 1);
  }

  const pendientes = citas?.filter((c) => c.estado === "por_confirmar").length ?? 0;

  return (
    <>
      <main className="mx-auto max-w-5xl px-5 py-8 sm:px-8">
        <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold tracking-tight">Agenda</h1>
            <p className="text-sm text-ink-2">
              {citas === null
                ? "Cargando…"
                : pendientes > 0
                  ? `${pendientes} ${pendientes === 1 ? "cita espera" : "citas esperan"} tu confirmación`
                  : "No hay citas por confirmar"}
            </p>
          </div>
          <label className="flex cursor-pointer items-center gap-2 text-sm text-ink-2">
            <input
              type="checkbox"
              checked={verCanceladas}
              onChange={(e) => setVerCanceladas(e.target.checked)}
              className="size-4 accent-[var(--accent)]"
            />
            Ver canceladas
          </label>
        </div>

        {aviso && (
          <p role="alert" className="mb-4 rounded-xl border border-danger/20 bg-danger/5 px-3.5 py-2.5 text-sm text-danger">
            {aviso}
          </p>
        )}

        {citas !== null && citas.length === 0 ? (
          <p className="rounded-2xl border border-line bg-white px-6 py-12 text-center text-sm text-ink-2">
            Aún no hay citas. Cuando alguien agende por el chat, aparecerá aquí.
          </p>
        ) : (
          <ul className="space-y-2">
            {citas?.map((c) => (
              <li
                key={c.id}
                className="flex flex-wrap items-center gap-x-5 gap-y-3 rounded-2xl border border-line bg-white p-4"
              >
                <div className="w-16 shrink-0 text-center">
                  <p className="font-mono text-base font-medium tabular-nums">{c.hora}</p>
                  <p className="text-[11px] uppercase tracking-wide text-ink-3">{formatearFecha(c.fecha)}</p>
                </div>
                <div className="min-w-0 flex-1 basis-48 border-l border-line pl-5">
                  <p className="truncate text-sm font-medium">{c.nombre}</p>
                  <p className="truncate text-xs text-ink-2">{c.motivo}</p>
                  <p className="mt-0.5 flex items-center gap-1 text-xs text-ink-3">
                    <Phone className="size-3" aria-hidden />
                    {c.telefono}
                  </p>
                </div>
                <span className={`shrink-0 rounded-full px-2.5 py-1 text-[11px] font-medium ${ETIQUETAS[c.estado].clases}`}>
                  {ETIQUETAS[c.estado].texto}
                </span>
                <div className="flex shrink-0 gap-2">
                  {c.estado === "por_confirmar" && (
                    <button
                      type="button"
                      onClick={() => void cambiar(c.id, "confirmada")}
                      className="press inline-flex cursor-pointer items-center gap-1.5 rounded-full bg-accent px-3.5 py-1.5 text-sm font-medium text-white hover:bg-accent-hover"
                    >
                      <Check className="size-4" aria-hidden />
                      Confirmar
                    </button>
                  )}
                  {c.estado !== "cancelada" ? (
                    <button
                      type="button"
                      onClick={() => void cambiar(c.id, "cancelada")}
                      className="press inline-flex cursor-pointer items-center gap-1.5 rounded-full border border-line px-3.5 py-1.5 text-sm text-ink-2 hover:border-danger hover:text-danger"
                    >
                      <X className="size-4" aria-hidden />
                      Cancelar
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => void cambiar(c.id, "por_confirmar")}
                      className="press inline-flex cursor-pointer items-center gap-1.5 rounded-full border border-line px-3.5 py-1.5 text-sm text-ink-2 hover:border-ink-3 hover:text-ink"
                    >
                      <RotateCcw className="size-4" aria-hidden />
                      Reactivar
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </main>
    </>
  );
}

type Vista = "resumen" | "citas" | "conversaciones" | "equipo" | "negocio";

function Interior({ usuario, alSalir }: { usuario: Usuario; alSalir: () => void }) {
  // Resumen y datos del negocio son del administrador; el personal entra directo a las citas.
  const esAdmin = usuario.rol === "admin";
  const [vista, setVista] = useState<Vista>(esAdmin ? "resumen" : "citas");
  const [negocio, setNegocio] = useState<string | null>(null);
  const [esperando, setEsperando] = useState(0);
  const [cambiandoClave, setCambiandoClave] = useState(false);

  useEffect(() => {
    if (usuario.negocio_slug) obtenerNegocio(usuario.negocio_slug).then((n) => setNegocio(n.nombre), () => {});
  }, [usuario.negocio_slug]);

  // El aviso de conversaciones en espera se ve desde cualquier pestaña.
  useEffect(() => {
    let activo = true;
    const contar = () =>
      conversacionesDelPanel("derivada").then(
        (l) => {
          if (activo) setEsperando(l.length);
        },
        () => {},
      );
    void contar();
    const intervalo = setInterval(contar, 15_000);
    return () => {
      activo = false;
      clearInterval(intervalo);
    };
  }, []);

  // En pantallas angostas las pestañas no caben: se desplazan, y un degradado en el borde avisa que hay más.
  const pestanasRef = useRef<HTMLDivElement>(null);
  const [hayMasPestanas, setHayMasPestanas] = useState(false);
  const medirPestanas = useCallback(() => {
    const el = pestanasRef.current;
    if (el) setHayMasPestanas(el.scrollLeft + el.clientWidth < el.scrollWidth - 2);
  }, []);
  useEffect(() => {
    const el = pestanasRef.current;
    if (!el) return;
    // Observa el contenedor y cada pestaña: el contador de "Conversaciones" cambia su ancho.
    const observador = new ResizeObserver(medirPestanas);
    observador.observe(el);
    el.querySelectorAll('[role="tab"]').forEach((pestana) => observador.observe(pestana));
    return () => observador.disconnect();
  }, [medirPestanas]);

  async function salir() {
    await cerrarSesion().catch(() => {});
    alSalir();
  }

  const pestana = (v: Vista, texto: string, aviso = 0) => (
    <button
      type="button"
      role="tab"
      aria-selected={vista === v}
      onClick={() => setVista(v)}
      className={`-mb-px inline-flex shrink-0 cursor-pointer items-center gap-2 border-b-2 px-1 py-3 text-sm whitespace-nowrap transition-colors duration-200 ${
        vista === v ? "border-accent font-medium text-ink" : "border-transparent text-ink-2 hover:text-ink"
      }`}
    >
      {texto}
      {aviso > 0 && (
        <span className="grid min-w-5 place-items-center rounded-full bg-accent px-1.5 text-[11px] font-medium text-white">
          {aviso}
        </span>
      )}
    </button>
  );

  return (
    <>
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex h-14 max-w-5xl items-center justify-between gap-4 px-5 sm:px-8">
          <p className="truncate text-sm font-semibold tracking-tight">{negocio ?? "Panel del negocio"}</p>
          <div className="flex shrink-0 items-center gap-3 text-sm text-ink-2">
            <span className="hidden sm:inline">{usuario.nombre}</span>
            <button
              type="button"
              onClick={() => setCambiandoClave(true)}
              className="press inline-flex cursor-pointer items-center gap-1.5 rounded-full border border-line px-3 py-1.5 hover:border-ink-3 hover:text-ink"
            >
              <KeyRound className="size-4" aria-hidden />
              Mi clave
            </button>
            <button
              type="button"
              onClick={() => void salir()}
              className="press inline-flex cursor-pointer items-center gap-1.5 rounded-full border border-line px-3 py-1.5 hover:border-ink-3 hover:text-ink"
            >
              <LogOut className="size-4" aria-hidden />
              Salir
            </button>
          </div>
        </div>
        <div
          ref={pestanasRef}
          onScroll={medirPestanas}
          role="tablist"
          aria-label="Secciones"
          style={
            hayMasPestanas
              ? {
                  maskImage: "linear-gradient(to right, #000 calc(100% - 2.5rem), transparent)",
                  WebkitMaskImage: "linear-gradient(to right, #000 calc(100% - 2.5rem), transparent)",
                }
              : undefined
          }
          className="scroll-thin mx-auto flex max-w-5xl gap-5 overflow-x-auto overscroll-x-contain px-5 sm:gap-6 sm:px-8"
        >
          {esAdmin && pestana("resumen", "Resumen")}
          {pestana("citas", "Citas")}
          {pestana("conversaciones", "Conversaciones", esperando)}
          {esAdmin && pestana("equipo", "Equipo")}
          {esAdmin && pestana("negocio", "Mi negocio")}
        </div>
      </header>
      {vista === "resumen" && <Resumen alSalir={alSalir} />}
      {vista === "citas" && <Citas alSalir={alSalir} />}
      {vista === "conversaciones" && <Bandeja alSalir={alSalir} />}
      {vista === "equipo" && <Equipo alSalir={alSalir} />}
      {vista === "negocio" && <NegocioForm alSalir={alSalir} />}
      {cambiandoClave && <CambiarClave alCerrar={() => setCambiandoClave(false)} alSalir={alSalir} />}
    </>
  );
}

/** Pantalla del panel: pide sesión y, con ella, muestra la agenda del negocio de la cuenta. */
export function Panel() {
  // undefined = comprobando si ya hay sesión; null = sin sesión.
  const [usuario, setUsuario] = useState<Usuario | null | undefined>(undefined);

  useEffect(() => {
    quienSoy().then(setUsuario, () => setUsuario(null));
  }, []);

  const salir = useCallback(() => setUsuario(null), []);

  if (usuario === undefined) return <p className="grid min-h-dvh place-items-center text-sm text-ink-2">Cargando…</p>;
  if (usuario === null) return <Acceso alEntrar={setUsuario} />;
  return <Interior usuario={usuario} alSalir={salir} />;
}

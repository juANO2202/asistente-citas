"use client";

import { KeyRound, UserCheck, UserMinus, UserPlus } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  activarMiembro,
  agregarAlEquipo,
  CLAVE_MIN,
  equipoDelPanel,
  ErrorApi,
  restablecerClaveDe,
  type Miembro,
} from "@/lib/api";

const campo =
  "h-11 w-full rounded-xl border border-line bg-white px-4 text-[15px] transition-colors duration-200 placeholder:text-ink-3 hover:border-ink-3 focus:border-accent focus:outline-none";
const botonSuave =
  "press inline-flex min-h-9 cursor-pointer items-center gap-1.5 rounded-full border border-line px-3.5 py-1.5 text-sm text-ink-2 hover:border-ink-3 hover:text-ink disabled:cursor-not-allowed disabled:opacity-50";

function haceTiempo(iso: string | null): string {
  if (!iso) return "Nunca ha entrado";
  const minutos = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60_000));
  if (minutos < 60) return "Entró hace un momento";
  const horas = Math.round(minutos / 60);
  if (horas < 24) return `Entró hace ${horas} h`;
  return `Entró hace ${Math.round(horas / 24)} d`;
}

function mensajeDe(err: unknown, alSalir: () => void): string {
  if (err instanceof ErrorApi) {
    if (err.estado === 401) alSalir();
    return err.message;
  }
  return "No se pudo completar la acción.";
}

function Fila({ m, alCambiar, alSalir }: { m: Miembro; alCambiar: (m: Miembro) => void; alSalir: () => void }) {
  const [clave, setClave] = useState<string | null>(null); // null = formulario cerrado
  const [ocupado, setOcupado] = useState(false);
  const [aviso, setAviso] = useState<{ tipo: "ok" | "error"; texto: string } | null>(null);
  const esPersonal = m.rol === "personal";

  async function cambiarActivo() {
    setOcupado(true);
    setAviso(null);
    try {
      alCambiar(await activarMiembro(m.id, !m.activo));
    } catch (err) {
      setAviso({ tipo: "error", texto: mensajeDe(err, alSalir) });
    } finally {
      setOcupado(false);
    }
  }

  async function restablecer(e: FormEvent) {
    e.preventDefault();
    if (clave === null) return;
    setOcupado(true);
    setAviso(null);
    try {
      await restablecerClaveDe(m.id, clave);
      setClave(null);
      setAviso({ tipo: "ok", texto: "Clave cambiada. Díselo a la persona: sus sesiones abiertas se cerraron." });
      alCambiar({ ...m, bloqueado: false });
    } catch (err) {
      setAviso({ tipo: "error", texto: mensajeDe(err, alSalir) });
    } finally {
      setOcupado(false);
    }
  }

  return (
    <li className={`rounded-2xl border border-line bg-white p-4 ${m.activo ? "" : "opacity-70"}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="flex flex-wrap items-center gap-2 text-sm font-medium">
            <span className="truncate">{m.nombre}</span>
            <span className="rounded-full bg-bg px-2 py-0.5 text-[11px] font-normal text-ink-2">
              {esPersonal ? "Personal" : "Administrador"}
            </span>
            {!m.activo && <span className="rounded-full bg-line px-2 py-0.5 text-[11px] font-normal text-ink-2">De baja</span>}
            {m.bloqueado && <span className="rounded-full bg-danger/10 px-2 py-0.5 text-[11px] font-normal text-danger">Bloqueada unos minutos</span>}
          </p>
          <p className="truncate text-xs text-ink-2">{m.email}</p>
          <p className="mt-0.5 text-xs text-ink-3">{haceTiempo(m.ultimo_acceso)}</p>
        </div>
        {esPersonal && (
          <div className="flex flex-wrap gap-2">
            <button type="button" className={botonSuave} disabled={ocupado} onClick={() => setClave(clave === null ? "" : null)}>
              <KeyRound className="size-4" aria-hidden />
              Nueva clave
            </button>
            <button type="button" className={botonSuave} disabled={ocupado} onClick={() => void cambiarActivo()}>
              {m.activo ? <UserMinus className="size-4" aria-hidden /> : <UserCheck className="size-4" aria-hidden />}
              {m.activo ? "Dar de baja" : "Dar de alta"}
            </button>
          </div>
        )}
      </div>

      {clave !== null && (
        <form onSubmit={(e) => void restablecer(e)} className="mt-3 flex flex-col gap-2 sm:flex-row">
          <label className="sr-only" htmlFor={`clave-${m.id}`}>
            Clave nueva para {m.nombre}
          </label>
          <input
            id={`clave-${m.id}`}
            type="text"
            autoComplete="off"
            autoCapitalize="none"
            spellCheck={false}
            className={campo}
            placeholder={`Clave nueva (mínimo ${CLAVE_MIN} caracteres)`}
            value={clave}
            onChange={(e) => setClave(e.target.value)}
          />
          <button
            type="submit"
            disabled={ocupado || clave.length < CLAVE_MIN}
            className="press h-11 shrink-0 cursor-pointer rounded-full bg-accent px-5 text-sm font-medium text-white hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-line disabled:text-ink-3"
          >
            Guardar clave
          </button>
        </form>
      )}
      {aviso && (
        <p
          role={aviso.tipo === "error" ? "alert" : "status"}
          className={`mt-3 rounded-xl border px-3 py-2 text-sm ${
            aviso.tipo === "error" ? "border-danger/20 bg-danger/5 text-danger" : "border-accent/20 bg-accent/5 text-accent"
          }`}
        >
          {aviso.texto}
        </p>
      )}
    </li>
  );
}

/** Pestaña «Equipo»: el administrador da de alta o de baja al personal y le fija la clave. */
export function Equipo({ alSalir }: { alSalir: () => void }) {
  const [equipo, setEquipo] = useState<Miembro[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [nuevo, setNuevo] = useState({ nombre: "", email: "", clave: "" });
  const [agregando, setAgregando] = useState(false);
  const [errorAlta, setErrorAlta] = useState<string | null>(null);

  const cargar = useCallback(() => {
    equipoDelPanel().then(
      (lista) => {
        setEquipo(lista);
        setError(null);
      },
      (err) => {
        if (err instanceof ErrorApi && err.estado === 401) alSalir();
        else setError("No se pudo cargar el equipo.");
      },
    );
  }, [alSalir]);
  useEffect(cargar, [cargar]);

  function reemplazar(m: Miembro) {
    setEquipo((lista) => lista?.map((x) => (x.id === m.id ? m : x)) ?? lista);
  }

  async function agregar(e: FormEvent) {
    e.preventDefault();
    setAgregando(true);
    setErrorAlta(null);
    try {
      await agregarAlEquipo(nuevo);
      setNuevo({ nombre: "", email: "", clave: "" });
      cargar();
    } catch (err) {
      setErrorAlta(mensajeDe(err, alSalir));
    } finally {
      setAgregando(false);
    }
  }

  const completo = nuevo.nombre.trim() !== "" && nuevo.email.includes("@") && nuevo.clave.length >= CLAVE_MIN;

  return (
    <main className="mx-auto max-w-5xl px-5 py-8 sm:px-8">
      <h1 className="text-xl font-semibold tracking-tight">Equipo</h1>
      <p className="mt-1 text-sm text-ink-2">
        El personal ve las citas y responde las conversaciones derivadas; no puede cambiar precios ni horarios.
      </p>

      {error && (
        <p role="alert" className="mt-4 rounded-xl border border-danger/20 bg-danger/5 px-3.5 py-2.5 text-sm text-danger">
          {error}
        </p>
      )}

      <ul className="mt-5 space-y-3">
        {equipo === null && !error && <li className="text-sm text-ink-2">Cargando…</li>}
        {equipo?.map((m) => (
          <Fila key={m.id} m={m} alCambiar={reemplazar} alSalir={alSalir} />
        ))}
      </ul>

      <form onSubmit={(e) => void agregar(e)} className="mt-8 rounded-2xl border border-line bg-white p-5">
        <h2 className="flex items-center gap-2 text-sm font-semibold">
          <UserPlus className="size-4 text-accent" aria-hidden />
          Agregar a una persona
        </h2>
        <p className="mt-1 text-xs text-ink-2">
          Tú fijas su clave inicial y se la dices en persona; ella puede cambiarla al entrar, con el botón «Mi clave».
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          <div>
            <label htmlFor="nuevo-nombre" className="mb-1 block text-xs text-ink-2">
              Nombre
            </label>
            <input id="nuevo-nombre" className={campo} maxLength={120} autoComplete="off" value={nuevo.nombre} onChange={(e) => setNuevo({ ...nuevo, nombre: e.target.value })} />
          </div>
          <div>
            <label htmlFor="nuevo-email" className="mb-1 block text-xs text-ink-2">
              Correo
            </label>
            <input id="nuevo-email" type="email" inputMode="email" autoCapitalize="none" autoComplete="off" className={campo} maxLength={254} value={nuevo.email} onChange={(e) => setNuevo({ ...nuevo, email: e.target.value })} />
          </div>
          <div>
            <label htmlFor="nuevo-clave" className="mb-1 block text-xs text-ink-2">
              Clave inicial (mínimo {CLAVE_MIN})
            </label>
            <input id="nuevo-clave" type="text" autoCapitalize="none" autoComplete="off" spellCheck={false} className={campo} maxLength={200} value={nuevo.clave} onChange={(e) => setNuevo({ ...nuevo, clave: e.target.value })} />
          </div>
        </div>
        {errorAlta && (
          <p role="alert" className="mt-3 rounded-xl border border-danger/20 bg-danger/5 px-3.5 py-2.5 text-sm text-danger">
            {errorAlta}
          </p>
        )}
        <button
          type="submit"
          disabled={!completo || agregando}
          className="press mt-4 h-11 cursor-pointer rounded-full bg-accent px-5 text-sm font-medium text-white hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-line disabled:text-ink-3"
        >
          {agregando ? "Agregando…" : "Agregar al equipo"}
        </button>
      </form>
    </main>
  );
}

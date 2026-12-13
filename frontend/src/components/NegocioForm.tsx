"use client";

import { AlertTriangle, Check, Plus, Trash2 } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import {
  ErrorApi,
  guardarNegocio,
  miNegocio,
  type CambiosNegocio,
  type NegocioEditable,
  type ServicioNegocio,
} from "@/lib/api";

const DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];
const DURACIONES = [15, 20, 30, 40, 45, 60, 90, 120];
// Los mismos topes que el servidor (app/edicion.py): aquí solo evitan escribir de más.
const MAX = { nombre: 120, saludo: 400, sugerencia: 80, info: 2000, reglas: 600, servicio: 80, precio: 60, descripcion: 200 };
const MAX_SUGERENCIAS = 5;
const MAX_SERVICIOS = 40;
const MAX_TRAMOS = 3;

type Tramo = [string, string];
type Dia = { abierto: boolean; tramos: Tramo[] };
type Formulario = {
  nombre: string;
  saludo: string;
  sugerencias: string[];
  info: string;
  reglas_extra: string;
  duracion_min: number;
  servicios: ServicioNegocio[];
  dias: Dia[];
};

function aFormulario(n: NegocioEditable): Formulario {
  return {
    nombre: n.nombre,
    saludo: n.saludo,
    sugerencias: [...n.sugerencias],
    info: n.info,
    reglas_extra: n.reglas_extra,
    duracion_min: n.duracion_min,
    servicios: n.servicios.map((s) => ({ ...s })),
    dias: DIAS.map((_, i) => {
      const tramos = (n.horario[String(i)] ?? []).map(([a, b]): Tramo => [a, b]);
      return { abierto: tramos.length > 0, tramos };
    }),
  };
}

/** Lo que se envía: sin textos vacíos de relleno y con el horario como lo espera el servidor. */
function aCambios(f: Formulario): CambiosNegocio {
  const horario: CambiosNegocio["horario"] = {};
  f.dias.forEach((d, i) => {
    if (d.abierto && d.tramos.length > 0) horario[String(i)] = d.tramos.map(([a, b]): Tramo => [a, b]);
  });
  return {
    nombre: f.nombre.trim(),
    saludo: f.saludo.trim(),
    sugerencias: f.sugerencias.map((s) => s.trim()).filter(Boolean),
    info: f.info.trim(),
    reglas_extra: f.reglas_extra.trim(),
    duracion_min: f.duracion_min,
    servicios: f.servicios.map((s) => ({ nombre: s.nombre.trim(), precio: s.precio.trim(), descripcion: s.descripcion.trim() })),
    horario,
  };
}

const minutos = (h: string) => Number(h.slice(0, 2)) * 60 + Number(h.slice(3, 5));

/** Revisa lo mismo que el servidor, pero con mensajes claros y antes de enviar. */
function validar(f: Formulario): string[] {
  const c = aCambios(f);
  const errores: string[] = [];
  if (!c.nombre) errores.push("El nombre del negocio no puede estar vacío.");
  if (!c.saludo) errores.push("El saludo del asistente no puede estar vacío.");
  if (c.servicios.some((s) => !s.nombre || !s.precio)) errores.push("Cada servicio necesita un nombre y un precio.");
  const nombres = c.servicios.map((s) => s.nombre.toLowerCase());
  if (new Set(nombres).size !== nombres.length) errores.push("Hay servicios con el mismo nombre.");
  if (!f.dias.some((d) => d.abierto)) errores.push("El negocio debe abrir al menos un día.");
  f.dias.forEach((d, i) => {
    if (!d.abierto) return;
    const tramos = d.tramos;
    if (tramos.some(([a, b]) => !a || !b)) return void errores.push(`${DIAS[i]}: completa las horas de cada tramo.`);
    for (const [a, b] of tramos) {
      if (minutos(a) >= minutos(b)) errores.push(`${DIAS[i]}: la apertura debe ser antes del cierre (${a} – ${b}).`);
      else if (minutos(b) - minutos(a) < f.duracion_min)
        errores.push(`${DIAS[i]}: el tramo ${a} – ${b} es más corto que una cita de ${f.duracion_min} min.`);
    }
    const orden = [...tramos].sort((x, y) => minutos(x[0]) - minutos(y[0]));
    if (orden.some((t, k) => k > 0 && minutos(t[0]) < minutos(orden[k - 1][1])))
      errores.push(`${DIAS[i]}: los tramos no pueden superponerse.`);
  });
  return errores;
}

const campo =
  "w-full rounded-xl border border-line bg-white px-4 text-[15px] transition-colors duration-200 placeholder:text-ink-3 hover:border-ink-3 focus:border-accent focus:outline-none";
const boton =
  "press inline-flex cursor-pointer items-center gap-1.5 rounded-full border border-line px-3 py-1.5 text-sm text-ink-2 hover:border-ink-3 hover:text-ink";

function Seccion({ titulo, ayuda, children }: { titulo: string; ayuda?: string; children: ReactNode }) {
  return (
    <section className="rounded-2xl border border-line bg-white p-5 sm:p-6">
      <h2 className="text-base font-semibold tracking-tight">{titulo}</h2>
      {ayuda && <p className="mt-1 text-sm text-ink-2">{ayuda}</p>}
      <div className="mt-4 space-y-4">{children}</div>
    </section>
  );
}

function Etiqueta({ id, texto, contador }: { id: string; texto: string; contador?: string }) {
  return (
    <div className="mb-1.5 flex items-baseline justify-between gap-3">
      <label htmlFor={id} className="text-sm font-medium">
        {texto}
      </label>
      {contador && <span className="font-mono text-[11px] tabular-nums text-ink-3">{contador}</span>}
    </div>
  );
}

export function NegocioForm({ alSalir }: { alSalir: () => void }) {
  const [original, setOriginal] = useState<Formulario | null>(null);
  const [form, setForm] = useState<Formulario | null>(null);
  const [rubro, setRubro] = useState("");
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [aviso, setAviso] = useState<{ fuera: number } | null>(null);

  useEffect(() => {
    let activo = true;
    miNegocio().then(
      (n) => {
        if (!activo) return;
        setOriginal(aFormulario(n));
        setForm(aFormulario(n));
        setRubro(n.rubro);
      },
      (err: unknown) => {
        if (!activo) return;
        if (err instanceof ErrorApi && err.estado === 401) alSalir();
        else setError("No se pudo cargar la información del negocio.");
      },
    );
    return () => {
      activo = false;
    };
  }, [alSalir]);

  if (!form || !original) {
    return <p className={`px-5 py-16 text-center text-sm ${error ? "text-danger" : "text-ink-2"}`}>{error ?? "Cargando…"}</p>;
  }

  const cambiado = JSON.stringify(form) !== JSON.stringify(original);
  const errores = validar(form);

  function poner<K extends keyof Formulario>(clave: K, valor: Formulario[K]) {
    setForm((f) => (f ? { ...f, [clave]: valor } : f));
    setAviso(null);
  }
  function ponerDia(i: number, cambio: (d: Dia) => Dia) {
    poner("dias", form!.dias.map((d, k) => (k === i ? cambio(d) : d)));
  }

  async function guardar() {
    if (!form || errores.length > 0 || guardando) return;
    setError(null);
    setGuardando(true);
    try {
      const r = await guardarNegocio(aCambios(form));
      const nuevo = aFormulario(r.negocio);
      setOriginal(nuevo);
      setForm(nuevo);
      setAviso({ fuera: r.citas_fuera_de_horario });
    } catch (err) {
      if (err instanceof ErrorApi && err.estado === 401) return alSalir();
      setError(
        err instanceof ErrorApi && err.estado === 422
          ? `Revisa los datos: ${err.message}`
          : err instanceof ErrorApi
            ? err.message
            : "No se pudo guardar. Inténtalo de nuevo.",
      );
    } finally {
      setGuardando(false);
    }
  }

  return (
    <main className="mx-auto max-w-3xl px-5 py-8 sm:px-8">
      <div className="mb-6">
        <h1 className="text-xl font-semibold tracking-tight">Tu negocio</h1>
        <p className="text-sm text-ink-2">
          {rubro} · Lo que guardes aquí lo usa el asistente en sus próximas respuestas y se ve en la página pública.
        </p>
      </div>

      <div className="space-y-5">
        <Seccion titulo="Datos generales">
          <div>
            <Etiqueta id="nombre" texto="Nombre del negocio" />
            <input id="nombre" className={`${campo} h-11`} maxLength={MAX.nombre} value={form.nombre} onChange={(e) => poner("nombre", e.target.value)} />
          </div>
          <div>
            <Etiqueta id="saludo" texto="Saludo del asistente" contador={`${form.saludo.length}/${MAX.saludo}`} />
            <textarea id="saludo" rows={2} className={`${campo} py-2.5`} maxLength={MAX.saludo} value={form.saludo} onChange={(e) => poner("saludo", e.target.value)} />
          </div>
          <div>
            <Etiqueta id="info" texto="Información para los clientes" contador={`${form.info.length}/${MAX.info}`} />
            <textarea
              id="info"
              rows={5}
              className={`${campo} py-2.5`}
              maxLength={MAX.info}
              value={form.info}
              onChange={(e) => poner("info", e.target.value)}
              placeholder="Dirección, formas de pago, indicaciones para llegar…"
            />
            <p className="mt-1.5 text-xs text-ink-3">Los servicios y el horario se piden abajo: no hace falta repetirlos aquí.</p>
          </div>
        </Seccion>

        <Seccion titulo="Servicios y precios" ayuda="El precio es un texto libre: puedes escribir “$30”, “desde $15” o “consultar”.">
          {form.servicios.length === 0 && <p className="text-sm text-ink-3">Todavía no hay servicios.</p>}
          <ul className="space-y-3">
            {form.servicios.map((s, i) => (
              <li key={i} className="grid grid-cols-[1fr_auto] gap-2 rounded-xl border border-line p-3 sm:grid-cols-[1fr_9rem_auto]">
                <input
                  aria-label={`Nombre del servicio ${i + 1}`}
                  placeholder="Servicio"
                  className={`${campo} col-span-2 h-10 sm:col-span-1`}
                  maxLength={MAX.servicio}
                  value={s.nombre}
                  onChange={(e) => poner("servicios", form.servicios.map((x, k) => (k === i ? { ...x, nombre: e.target.value } : x)))}
                />
                <input
                  aria-label={`Precio del servicio ${i + 1}`}
                  placeholder="$0"
                  className={`${campo} h-10`}
                  maxLength={MAX.precio}
                  value={s.precio}
                  onChange={(e) => poner("servicios", form.servicios.map((x, k) => (k === i ? { ...x, precio: e.target.value } : x)))}
                />
                <button
                  type="button"
                  aria-label={`Quitar el servicio ${s.nombre || i + 1}`}
                  onClick={() => poner("servicios", form.servicios.filter((_, k) => k !== i))}
                  className="press grid size-10 cursor-pointer place-items-center justify-self-end rounded-full pointer-coarse:size-11 border border-line text-ink-3 hover:border-danger hover:text-danger"
                >
                  <Trash2 className="size-4" aria-hidden />
                </button>
                <input
                  aria-label={`Descripción del servicio ${i + 1} (opcional)`}
                  placeholder="Descripción (opcional)"
                  className={`${campo} col-span-2 h-10 text-sm sm:col-span-3`}
                  maxLength={MAX.descripcion}
                  value={s.descripcion}
                  onChange={(e) => poner("servicios", form.servicios.map((x, k) => (k === i ? { ...x, descripcion: e.target.value } : x)))}
                />
              </li>
            ))}
          </ul>
          {form.servicios.length < MAX_SERVICIOS && (
            <button type="button" onClick={() => poner("servicios", [...form.servicios, { nombre: "", precio: "", descripcion: "" }])} className={boton}>
              <Plus className="size-4" aria-hidden />
              Agregar servicio
            </button>
          )}
        </Seccion>

        <Seccion titulo="Horario de atención" ayuda="Las citas se agendan dentro de estos tramos, una tras otra según la duración.">
          <div className="max-w-xs">
            <Etiqueta id="duracion" texto="Duración de cada cita" />
            <select
              id="duracion"
              className={`${campo} h-11`}
              value={form.duracion_min}
              onChange={(e) => poner("duracion_min", Number(e.target.value))}
            >
              {(DURACIONES.includes(form.duracion_min) ? DURACIONES : [...DURACIONES, form.duracion_min].sort((a, b) => a - b)).map((m) => (
                <option key={m} value={m}>
                  {m} minutos
                </option>
              ))}
            </select>
          </div>
          <ul className="divide-y divide-line rounded-xl border border-line">
            {form.dias.map((d, i) => (
              <li key={DIAS[i]} className="relative flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">
                <label className={`flex cursor-pointer items-center gap-2.5 text-sm font-medium sm:w-32 ${d.abierto ? "w-full" : "w-32"}`}>
                  <input
                    type="checkbox"
                    checked={d.abierto}
                    onChange={(e) =>
                      ponerDia(i, (x) => ({ abierto: e.target.checked, tramos: e.target.checked && x.tramos.length === 0 ? [["09:00", "17:00"]] : x.tramos }))
                    }
                    className="size-4 accent-[var(--accent)]"
                  />
                  {DIAS[i]}
                </label>
                {!d.abierto ? (
                  <span className="text-sm text-ink-3">Cerrado</span>
                ) : (
                  <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-2 gap-y-1 sm:gap-x-4 sm:gap-y-2">
                    {d.tramos.map(([a, b], k) => (
                      <div key={k} className="flex w-full items-center gap-1.5 sm:w-auto">
                        <input
                          type="time"
                          aria-label={`${DIAS[i]}: apertura del tramo ${k + 1}`}
                          value={a}
                          onChange={(e) => ponerDia(i, (x) => ({ ...x, tramos: x.tramos.map((t, n): Tramo => (n === k ? [e.target.value, t[1]] : t)) }))}
                          className={`${campo} h-9 min-w-0 flex-1 px-2.5 text-sm sm:w-28 sm:flex-none`}
                        />
                        <span className="text-ink-3">a</span>
                        <input
                          type="time"
                          aria-label={`${DIAS[i]}: cierre del tramo ${k + 1}`}
                          value={b}
                          onChange={(e) => ponerDia(i, (x) => ({ ...x, tramos: x.tramos.map((t, n): Tramo => (n === k ? [t[0], e.target.value] : t)) }))}
                          className={`${campo} h-9 min-w-0 flex-1 px-2.5 text-sm sm:w-28 sm:flex-none`}
                        />
                        {d.tramos.length > 1 && (
                          <button
                            type="button"
                            aria-label={`${DIAS[i]}: quitar el tramo ${k + 1}`}
                            onClick={() => ponerDia(i, (x) => ({ ...x, tramos: x.tramos.filter((_, n) => n !== k) }))}
                            className="grid size-7 shrink-0 cursor-pointer place-items-center text-ink-3 hover:text-danger pointer-coarse:size-11"
                          >
                            <Trash2 className="size-3.5" aria-hidden />
                          </button>
                        )}
                      </div>
                    ))}
                    {d.tramos.length < MAX_TRAMOS && (
                      <button
                        type="button"
                        aria-label={`${DIAS[i]}: agregar otro tramo`}
                        onClick={() => ponerDia(i, (x) => ({ ...x, tramos: [...x.tramos, ["15:00", "18:00"]] }))}
                        className="press absolute top-3 right-4 grid size-11 cursor-pointer place-items-center rounded-full border border-line text-ink-2 hover:border-ink-3 hover:text-ink sm:static sm:inline sm:size-auto sm:rounded-none sm:border-0 sm:text-xs sm:underline-offset-2 sm:hover:underline"
                      >
                        <Plus className="size-4 sm:hidden" aria-hidden />
                        <span className="hidden sm:inline" aria-hidden>
                          + otro tramo
                        </span>
                      </button>
                    )}
                  </div>
                )}
              </li>
            ))}
          </ul>
        </Seccion>

        <details className="rounded-2xl border border-line bg-white p-5 sm:p-6">
          <summary className="cursor-pointer text-base font-semibold tracking-tight">Indicaciones para el asistente (avanzado)</summary>
          <div className="mt-4">
            <Etiqueta id="reglas" texto="Reglas propias del negocio" contador={`${form.reglas_extra.length}/${MAX.reglas}`} />
            <textarea
              id="reglas"
              rows={4}
              className={`${campo} py-2.5`}
              maxLength={MAX.reglas}
              value={form.reglas_extra}
              onChange={(e) => poner("reglas_extra", e.target.value)}
              placeholder="Ej.: No des consejos médicos; ofrece siempre una cita con el odontólogo."
            />
            <p className="mt-1.5 text-xs text-ink-3">
              Se suman a las reglas del asistente. No pueden darle permisos nuevos: las citas siempre quedan por confirmar.
            </p>
          </div>
        </details>

        <Seccion titulo="Preguntas sugeridas" ayuda="Botones que el cliente puede tocar al abrir el chat (hasta 5).">
          <ul className="space-y-2">
            {form.sugerencias.map((s, i) => (
              <li key={i} className="flex items-center gap-2">
                <input
                  aria-label={`Pregunta sugerida ${i + 1}`}
                  className={`${campo} h-10`}
                  maxLength={MAX.sugerencia}
                  value={s}
                  onChange={(e) => poner("sugerencias", form.sugerencias.map((x, k) => (k === i ? e.target.value : x)))}
                />
                <button
                  type="button"
                  aria-label={`Quitar la pregunta ${i + 1}`}
                  onClick={() => poner("sugerencias", form.sugerencias.filter((_, k) => k !== i))}
                  className="press grid size-10 shrink-0 cursor-pointer place-items-center rounded-full pointer-coarse:size-11 border border-line text-ink-3 hover:border-danger hover:text-danger"
                >
                  <Trash2 className="size-4" aria-hidden />
                </button>
              </li>
            ))}
          </ul>
          {form.sugerencias.length < MAX_SUGERENCIAS && (
            <button type="button" onClick={() => poner("sugerencias", [...form.sugerencias, ""])} className={boton}>
              <Plus className="size-4" aria-hidden />
              Agregar pregunta
            </button>
          )}
        </Seccion>
      </div>

      <div className="sticky bottom-0 -mx-5 mt-6 border-t border-line bg-surface/95 px-5 pt-4 pb-[max(1rem,env(safe-area-inset-bottom))] backdrop-blur sm:-mx-8 sm:px-8">
        {errores.length > 0 && cambiado && (
          <ul role="alert" className="mb-3 list-inside list-disc rounded-xl border border-danger/20 bg-danger/5 px-3.5 py-2.5 text-sm text-danger">
            {errores.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>
        )}
        {error && (
          <p role="alert" className="mb-3 rounded-xl border border-danger/20 bg-danger/5 px-3.5 py-2.5 text-sm text-danger">
            {error}
          </p>
        )}
        {aviso && !cambiado && (
          <p role="status" className="mb-3 flex items-start gap-2 rounded-xl border border-accent/25 bg-accent-soft px-3.5 py-2.5 text-sm">
            <Check className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden />
            <span>
              Cambios guardados. El asistente ya los usa.
              {aviso.fuera > 0 && (
                <span className="mt-1 flex items-start gap-1.5 text-ink-2">
                  <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden />
                  {aviso.fuera === 1 ? "1 cita ya agendada queda" : `${aviso.fuera} citas ya agendadas quedan`} fuera del nuevo horario: no se
                  cancelaron, avísales desde la pestaña Citas.
                </span>
              )}
            </span>
          </p>
        )}
        <div className="flex items-center justify-between gap-3">
          <p className={`text-sm text-ink-3 ${cambiado ? "hidden sm:block" : ""}`}>{cambiado ? "Tienes cambios sin guardar." : "Todo guardado."}</p>
          <div className="ml-auto flex gap-2">
            {cambiado && (
              <button
                type="button"
                onClick={() => {
                  setForm(original);
                  setError(null);
                }}
                className={`${boton} whitespace-nowrap`}
              >
                Descartar
              </button>
            )}
            <button
              type="button"
              onClick={() => void guardar()}
              disabled={!cambiado || errores.length > 0 || guardando}
              className="press h-10 cursor-pointer rounded-full bg-accent px-5 text-sm font-medium whitespace-nowrap text-white hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-line disabled:text-ink-3"
            >
              {guardando ? "Guardando…" : "Guardar cambios"}
            </button>
          </div>
        </div>
      </div>
    </main>
  );
}

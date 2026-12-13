const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type EstadoCita = "por_confirmar" | "confirmada";

export type Cita = {
  nombre: string;
  fecha: string; // AAAA-MM-DD
  hora: string; // HH:MM
  motivo: string;
  estado: EstadoCita;
};

export type Negocio = {
  slug: string;
  nombre: string;
  rubro: string;
  saludo: string;
  sugerencias: string[];
};

// `respuesta` llega vacía cuando una persona del negocio ya está atendiendo y no hace falta avisar nada.
type RespuestaChat = { respuesta: string; sesion_id: string; derivada: boolean };

export type NovedadesChat = {
  mensajes: { orden: number; texto: string; creado_en: string }[];
  estado: "ia" | "derivada" | "resuelta";
  hasta: number;
};

async function pedir<T>(ruta: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${ruta}`, { cache: "no-store", ...init });
  if (!res.ok) throw new Error(`Error ${res.status}`);
  return res.json();
}

export const obtenerNegocios = () => pedir<Negocio[]>("/negocios");

export const obtenerNegocio = (slug: string) => pedir<Negocio>(`/negocios/${encodeURIComponent(slug)}`);

export const obtenerCitas = (slug: string) => pedir<Cita[]>(`/negocios/${encodeURIComponent(slug)}/citas`);

export const enviarMensaje = (slug: string, mensaje: string, sesionId: string | null) =>
  pedir<RespuestaChat>(`/negocios/${encodeURIComponent(slug)}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mensaje, sesion_id: sesionId }),
  });

/** Respuestas que el personal escribió en esta conversación (el cliente las pide cada pocos segundos). */
export const obtenerNovedades = (slug: string, sesionId: string, desde: number) =>
  pedir<NovedadesChat>(
    `/negocios/${encodeURIComponent(slug)}/chat/${encodeURIComponent(sesionId)}/novedades?desde=${desde}`,
  );

// ---- Panel del negocio (requiere sesión: la cookie la pone el servidor, el JS nunca la ve) ----

export type EstadoCitaPanel = EstadoCita | "cancelada";

export type CitaPanel = {
  id: number;
  nombre: string;
  telefono: string;
  fecha: string;
  hora: string;
  motivo: string;
  estado: EstadoCitaPanel;
};

export type Usuario = {
  email: string;
  nombre: string;
  rol: "personal" | "admin" | "superadmin";
  negocio_slug: string | null;
};

export class ErrorApi extends Error {
  constructor(
    readonly estado: number,
    mensaje: string,
  ) {
    super(mensaje);
  }
}

async function pedirConSesion<T>(ruta: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${ruta}`, {
    cache: "no-store",
    credentials: "include",
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!res.ok) {
    const cuerpo = await res.json().catch(() => null);
    const detalle = cuerpo?.detail;
    const mensaje =
      typeof detalle === "string"
        ? detalle
        : Array.isArray(detalle) && typeof detalle[0]?.msg === "string"
          ? detalle[0].msg
          : `Error ${res.status}`;
    throw new ErrorApi(res.status, mensaje);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

export const iniciarSesion = (email: string, clave: string) =>
  pedirConSesion<Usuario>("/auth/login", { method: "POST", body: JSON.stringify({ email, clave }) });

export const cerrarSesion = () => pedirConSesion<void>("/auth/logout", { method: "POST" });

export const quienSoy = () => pedirConSesion<Usuario>("/auth/yo");

export const citasDelPanel = (incluirCanceladas: boolean) =>
  pedirConSesion<CitaPanel[]>(`/panel/citas?incluir_canceladas=${incluirCanceladas}`);

export const cambiarEstadoCita = (id: number, estado: EstadoCitaPanel) =>
  pedirConSesion<CitaPanel>(`/panel/citas/${id}/estado`, { method: "POST", body: JSON.stringify({ estado }) });

// ---- Bandeja de conversaciones derivadas ----

export type ConversacionResumen = {
  id: string;
  estado: "derivada" | "resuelta";
  motivo: string | null;
  derivada_en: string | null;
  resuelta_en: string | null;
  actualizada_en: string;
  vista_previa: string;
  mensajes: number;
  canal: "web" | "whatsapp";
  contacto: string | null; // en WhatsApp: el número del cliente, solo dígitos
  contacto_nombre: string | null;
};

export type MensajeConversacion = {
  orden: number;
  rol: "usuario" | "asistente" | "persona";
  texto: string;
  creado_en: string;
  autor: string | null;
};

export type ConversacionDetalle = {
  id: string;
  estado: "ia" | "derivada" | "resuelta";
  motivo: string | null;
  derivada_en: string | null;
  resuelta_en: string | null;
  mensajes: MensajeConversacion[];
  canal: "web" | "whatsapp";
  contacto: string | null;
  contacto_nombre: string | null;
};

export const conversacionesDelPanel = (estado: "derivada" | "resuelta") =>
  pedirConSesion<ConversacionResumen[]>(`/panel/conversaciones?estado=${estado}`);

export const verConversacion = (id: string) =>
  pedirConSesion<ConversacionDetalle>(`/panel/conversaciones/${encodeURIComponent(id)}`);

export const responderConversacion = (id: string, texto: string) =>
  pedirConSesion<{ orden: number }>(`/panel/conversaciones/${encodeURIComponent(id)}/mensajes`, {
    method: "POST",
    body: JSON.stringify({ texto }),
  });

export const resolverConversacion = (id: string) =>
  pedirConSesion<void>(`/panel/conversaciones/${encodeURIComponent(id)}/resolver`, { method: "POST" });

// ---- Información del negocio y métricas (solo administrador) ----

export type ServicioNegocio = { nombre: string; precio: string; descripcion: string };

export type NegocioEditable = {
  slug: string;
  rubro: string;
  nombre: string;
  saludo: string;
  sugerencias: string[];
  info: string;
  reglas_extra: string;
  duracion_min: number;
  servicios: ServicioNegocio[];
  // día de la semana ("0" = lunes ... "6") -> tramos [apertura, cierre]; un día ausente está cerrado
  horario: Record<string, [string, string][]>;
};

export type CambiosNegocio = Omit<NegocioEditable, "slug" | "rubro">;

export type NegocioGuardado = { negocio: NegocioEditable; citas_fuera_de_horario: number };

export type ResumenPanel = {
  citas: {
    proximos_7_dias: number;
    por_confirmar: number;
    este_mes: number;
    canceladas_este_mes: number;
    por_dia: { fecha: string; total: number }[];
  };
  conversaciones: {
    este_mes: number;
    derivadas_este_mes: number;
    resueltas_solo_por_el_asistente: number;
    en_espera: number;
  };
};

export const miNegocio = () => pedirConSesion<NegocioEditable>("/panel/negocio");

export const guardarNegocio = (cambios: CambiosNegocio) =>
  pedirConSesion<NegocioGuardado>("/panel/negocio", { method: "PUT", body: JSON.stringify(cambios) });

export const resumenDelPanel = () => pedirConSesion<ResumenPanel>("/panel/resumen");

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

type RespuestaChat = { respuesta: string; sesion_id: string; derivada: boolean };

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
    throw new ErrorApi(res.status, typeof cuerpo?.detail === "string" ? cuerpo.detail : `Error ${res.status}`);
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

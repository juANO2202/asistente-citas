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

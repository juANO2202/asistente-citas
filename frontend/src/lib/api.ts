const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Cita = {
  nombre: string;
  telefono: string;
  fecha: string; // AAAA-MM-DD
  hora: string; // HH:MM
  motivo: string;
};

type RespuestaChat = { respuesta: string; sesion_id: string };

export async function enviarMensaje(
  mensaje: string,
  sesionId: string | null,
): Promise<RespuestaChat> {
  const res = await fetch(`${API_URL}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mensaje, sesion_id: sesionId }),
  });
  if (!res.ok) throw new Error(`Error ${res.status}`);
  return res.json();
}

export async function obtenerCitas(): Promise<Cita[]> {
  const res = await fetch(`${API_URL}/citas`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Error ${res.status}`);
  return res.json();
}

import { CalendarDays } from "lucide-react";
import type { Cita } from "@/lib/api";

function formatearFecha(fecha: string): string {
  // Fecha fija (AAAA-MM-DD): se interpreta en UTC para evitar desfases por zona horaria.
  return new Date(`${fecha}T00:00:00Z`).toLocaleDateString("es-EC", {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  });
}

export function Agenda({ citas }: { citas: Cita[] }) {
  const ordenadas = [...citas].sort((a, b) => `${a.fecha} ${a.hora}`.localeCompare(`${b.fecha} ${b.hora}`));

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex items-center justify-between border-b border-line px-5 py-4">
        <div>
          <h3 className="text-sm font-medium">Agenda del consultorio</h3>
          <p className="text-xs text-ink-2">Se actualiza con cada cita agendada</p>
        </div>
        <span className="rounded-full bg-accent-soft px-2.5 py-1 font-mono text-xs text-accent tabular-nums">
          {citas.length} {citas.length === 1 ? "cita" : "citas"}
        </span>
      </div>

      {ordenadas.length === 0 ? (
        <div className="flex flex-1 flex-col items-center justify-center gap-3 px-8 py-10 text-center">
          <div className="grid size-11 place-items-center rounded-full bg-surface text-ink-3">
            <CalendarDays className="size-5" aria-hidden />
          </div>
          <p className="max-w-52 text-sm leading-relaxed text-ink-2">
            Aún no hay citas. Agenda una desde el chat y aparecerá aquí.
          </p>
        </div>
      ) : (
        <ul className="scroll-thin flex-1 space-y-2 overflow-y-auto p-4">
          {ordenadas.map((c) => (
            <li
              key={`${c.fecha}-${c.hora}`}
              className="msg-in flex items-center gap-4 rounded-xl border border-line bg-white p-3.5"
            >
              <div className="w-14 shrink-0 text-center">
                <p className="font-mono text-base font-medium tabular-nums">{c.hora}</p>
                <p className="text-[11px] uppercase tracking-wide text-ink-3">{formatearFecha(c.fecha)}</p>
              </div>
              <div className="min-w-0 border-l border-line pl-4">
                <p className="truncate text-sm font-medium">{c.nombre}</p>
                <p className="truncate text-xs text-ink-2">{c.motivo}</p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

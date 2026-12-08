import { BadgeCheck, CalendarCheck, Clock, MessageSquareText, ShieldCheck, UserRoundCheck } from "lucide-react";
import { Reveal } from "./Reveal";

const PASOS = [
  {
    icono: MessageSquareText,
    titulo: "El paciente escribe",
    texto: "Por la web o por WhatsApp, a cualquier hora. Pregunta precios, horarios o pide una cita.",
  },
  {
    icono: BadgeCheck,
    titulo: "El asistente responde con datos reales",
    texto: "Consulta la información del consultorio. Nunca inventa un precio ni un horario.",
  },
  {
    icono: CalendarCheck,
    titulo: "La cita queda agendada",
    texto: "Revisa la disponibilidad, confirma los datos con el paciente y la registra en la agenda.",
  },
];

const BENEFICIOS = [
  {
    icono: Clock,
    titulo: "Responde en segundos",
    texto: "Los pacientes no esperan a que alguien vea el mensaje. Menos consultas perdidas fuera de horario.",
  },
  {
    icono: ShieldCheck,
    titulo: "No inventa información",
    texto: "Precios, horarios y servicios salen siempre de los datos del consultorio, no de la imaginación del modelo.",
  },
  {
    icono: CalendarCheck,
    titulo: "Agenda sin choques",
    texto: "Verifica la disponibilidad antes de confirmar. Una hora ocupada nunca se agenda dos veces.",
  },
  {
    icono: UserRoundCheck,
    titulo: "Pasa a una persona cuando hace falta",
    texto: "Si el paciente pide hablar con alguien o la consulta es médica, lo deriva al personal.",
  },
];

export function ComoFunciona() {
  return (
    <section id="como-funciona" className="mx-auto max-w-6xl px-5 py-24 sm:px-8 sm:py-32">
      <Reveal>
        <p className="font-mono text-xs tracking-widest text-accent uppercase">Cómo funciona</p>
        <h2 className="mt-4 max-w-2xl text-balance text-[clamp(1.9rem,4vw,3rem)] leading-[1.08] font-semibold tracking-[-0.03em]">
          De la pregunta a la cita, sin que nadie levante el teléfono.
        </h2>
      </Reveal>

      <ol className="mt-14 grid gap-4 md:grid-cols-3">
        {PASOS.map((p, i) => (
          <li key={p.titulo}>
            <Reveal indice={i} className="h-full">
              <div className="flex h-full flex-col rounded-2xl border border-line bg-white p-7 transition-colors duration-300 hover:border-ink-3">
                <div className="flex items-center justify-between">
                  <span className="grid size-10 place-items-center rounded-xl bg-accent-soft text-accent">
                    <p.icono className="size-5" aria-hidden />
                  </span>
                  <span className="font-mono text-sm text-ink-3 tabular-nums">0{i + 1}</span>
                </div>
                <h3 className="mt-8 text-lg leading-snug font-medium tracking-tight">{p.titulo}</h3>
                <p className="mt-2 text-[15px] leading-relaxed text-ink-2">{p.texto}</p>
              </div>
            </Reveal>
          </li>
        ))}
      </ol>
    </section>
  );
}

export function Beneficios() {
  return (
    <section id="beneficios" className="border-t border-line bg-surface">
      <div className="mx-auto max-w-6xl px-5 py-24 sm:px-8 sm:py-32">
        <Reveal>
          <p className="font-mono text-xs tracking-widest text-accent uppercase">Beneficios</p>
          <h2 className="mt-4 max-w-2xl text-balance text-[clamp(1.9rem,4vw,3rem)] leading-[1.08] font-semibold tracking-[-0.03em]">
            Pensado para consultorios que no pueden perder pacientes.
          </h2>
        </Reveal>

        <div className="mt-14 grid gap-4 sm:grid-cols-2">
          {BENEFICIOS.map((b, i) => (
            <Reveal key={b.titulo} indice={i % 2} className="h-full">
              <div className="h-full rounded-2xl border border-line bg-white p-8">
                <b.icono className="size-5 text-accent" aria-hidden />
                <h3 className="mt-6 text-lg font-medium tracking-tight">{b.titulo}</h3>
                <p className="mt-2 max-w-md text-[15px] leading-relaxed text-ink-2">{b.texto}</p>
              </div>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}

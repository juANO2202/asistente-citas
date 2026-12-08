import { ArrowDown, Check } from "lucide-react";

const retardo = (ms: number) => ({ "--d": `${ms}ms` }) as React.CSSProperties;

export function Hero() {
  return (
    <section className="mx-auto max-w-6xl px-5 pt-20 pb-14 text-center sm:px-8 sm:pt-28 sm:pb-20">
      <p
        style={retardo(0)}
        className="rise mx-auto inline-flex items-center gap-2 rounded-full border border-line bg-white px-3.5 py-1.5 text-xs font-medium text-ink-2"
      >
        <span className="size-1.5 rounded-full bg-accent" aria-hidden />
        Atención 24/7 por chat y WhatsApp
      </p>

      <h1
        style={retardo(80)}
        className="rise mx-auto mt-7 max-w-5xl text-balance text-[clamp(2.4rem,5.6vw,4.3rem)] leading-[1.04] font-semibold tracking-[-0.035em]"
      >
        <span className="text-ink-3">Tus pacientes agendan solos.</span>
        <br />
        Tu equipo se enfoca en atenderlos.
      </h1>

      <p
        style={retardo(180)}
        className="rise mx-auto mt-7 max-w-2xl text-pretty text-lg leading-relaxed text-ink-2"
      >
        Un asistente con IA responde precios y horarios, revisa disponibilidad y agenda citas a
        cualquier hora. Sin llamadas perdidas ni citas olvidadas.
      </p>

      <div style={retardo(260)} className="rise mt-9 flex flex-col items-center justify-center gap-3 sm:flex-row">
        <a
          href="#demo"
          className="press inline-flex h-12 items-center gap-2 rounded-full bg-accent px-6 text-[15px] font-medium text-white hover:bg-accent-hover"
        >
          Probar la demo
          <ArrowDown className="size-4" aria-hidden />
        </a>
        <a
          href="#como-funciona"
          className="press inline-flex h-12 items-center rounded-full border border-line bg-white px-6 text-[15px] font-medium hover:border-ink-3"
        >
          Cómo funciona
        </a>
      </div>

      <p style={retardo(340)} className="rise mt-6 inline-flex items-center gap-2 text-sm text-ink-2">
        <Check className="size-4 text-accent" strokeWidth={2.5} aria-hidden />
        La demo de abajo es real: escribe como si fueras un paciente.
      </p>
    </section>
  );
}

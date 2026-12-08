import { ListaDemos } from "@/components/ListaDemos";

export default function IndiceDemos() {
  return (
    <>
      <h1 className="text-[clamp(1.6rem,3vw,2.2rem)] font-semibold tracking-[-0.03em]">Demos por negocio</h1>
      <p className="mt-2 max-w-xl text-[15px] leading-relaxed text-ink-2">
        Cada demo es el asistente configurado con los servicios, precios y horarios de un negocio. Elige una para
        probarla como si fueras un cliente.
      </p>
      <ListaDemos />
    </>
  );
}

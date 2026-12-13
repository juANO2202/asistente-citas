const ENLACES = [
  { href: "#como-funciona", texto: "Cómo funciona" },
  { href: "#beneficios", texto: "Beneficios" },
];

export function Nav() {
  return (
    <header className="sticky top-0 z-50 border-b border-line/70 bg-white/75 backdrop-blur-xl backdrop-saturate-150">
      <nav aria-label="Principal" className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8">
        <a href="#" className="tap text-[15px] font-semibold tracking-tight">
          Asistente de citas
        </a>

        <div className="flex items-center gap-1 sm:gap-2">
          {ENLACES.map((e) => (
            <a
              key={e.href}
              href={e.href}
              className="hidden rounded-full px-3.5 py-2 text-sm text-ink-2 transition-colors duration-200 hover:text-ink sm:block"
            >
              {e.texto}
            </a>
          ))}
          <a
            href="#demo"
            className="press tap ml-1 rounded-full bg-ink px-4 py-2 text-sm font-medium text-white hover:bg-ink/85"
          >
            Probar la demo
          </a>
        </div>
      </nav>
    </header>
  );
}

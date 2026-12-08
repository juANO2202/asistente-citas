"use client";

import { useEffect, useRef, type ReactNode } from "react";

/** Revela el contenido una vez al entrar en pantalla. `indice` escalona los hermanos (70 ms c/u). */
export function Reveal({
  children,
  indice = 0,
  className = "",
}: {
  children: ReactNode;
  indice?: number;
  className?: string;
}) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const observador = new IntersectionObserver(
      ([entrada]) => {
        if (entrada.isIntersecting) {
          el.dataset.visible = "true";
          observador.disconnect();
        }
      },
      { rootMargin: "0px 0px -80px 0px" },
    );
    observador.observe(el);
    return () => observador.disconnect();
  }, []);

  return (
    <div ref={ref} className={`reveal ${className}`} style={{ "--i": indice } as React.CSSProperties}>
      {children}
    </div>
  );
}

import { Demo } from "@/components/Demo";
import { Footer } from "@/components/Footer";
import { Hero } from "@/components/Hero";
import { Nav } from "@/components/Nav";
import { Beneficios, ComoFunciona } from "@/components/Secciones";

export default function Home() {
  return (
    <>
      <Nav />
      <main className="flex-1">
        <Hero />
        <section id="demo" aria-label="Demo del asistente" className="mx-auto max-w-6xl px-5 sm:px-8">
          <Demo slug="consultorio-demo" />
        </section>
        <ComoFunciona />
        <Beneficios />
      </main>
      <Footer />
    </>
  );
}

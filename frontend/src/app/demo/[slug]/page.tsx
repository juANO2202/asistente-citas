import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { Suspense } from "react";
import { Demo } from "@/components/Demo";

async function Contenido({ params }: { params: PageProps<"/demo/[slug]">["params"] }) {
  const { slug } = await params;
  return <Demo slug={slug} alto="h-[calc(100dvh-14rem)] min-h-[30rem]" />;
}

export default function PaginaDemo({ params }: PageProps<"/demo/[slug]">) {
  return (
    <>
      <Link
        href="/demo"
        className="tap mb-5 inline-flex items-center gap-2 text-sm text-ink-2 transition-colors duration-200 hover:text-ink"
      >
        <ArrowLeft className="size-4" aria-hidden />
        Todas las demos
      </Link>
      <Suspense fallback={<div className="h-[30rem] rounded-3xl border border-line bg-white" />}>
        <Contenido params={params} />
      </Suspense>
    </>
  );
}

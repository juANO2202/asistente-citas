import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Asistente de citas con IA para consultorios",
  description:
    "Un asistente con IA que responde precios y horarios, revisa disponibilidad y agenda citas por chat y WhatsApp, las 24 horas.",
};

export const viewport: Viewport = {
  themeColor: "#ffffff",
  // La página llega hasta los bordes (los insets se aplican con env()) y el teclado achica el área visible.
  viewportFit: "cover",
  interactiveWidget: "resizes-content",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="es" className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col">{children}</body>
    </html>
  );
}

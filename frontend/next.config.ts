import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Para probar desde el celular: el servidor de desarrollo acepta peticiones que llegan por la
  // IP de la PC en la red local (192.168.x.x, 10.x.x.x, 172.x.x.x). Solo afecta a `next dev`.
  allowedDevOrigins: ["192.168.*.*", "10.*.*.*", "172.*.*.*"],
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;

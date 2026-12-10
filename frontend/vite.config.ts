import path from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Em Docker, aponte para o serviço do backend (ex.: http://backend:8000).
const proxyTarget = process.env.VITE_PROXY_TARGET ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@": path.resolve(import.meta.dirname, "./src"),
    },
  },
  server: {
    host: "0.0.0.0",
    port: 5173,
    proxy: {
      // Mesma origem para o navegador: cookies HttpOnly funcionam sem CORS.
      "/api": {
        target: proxyTarget,
        changeOrigin: false,
        ws: true,
      },
    },
  },
});

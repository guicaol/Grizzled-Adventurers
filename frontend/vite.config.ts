import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Em produção o app vive em guimorio.com.br/grizzled (o nginx remove o prefixo antes de chegar ao uvicorn).
export default defineConfig(({ mode }) => ({
  base: mode === "production" ? "/grizzled/" : "/",
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": "http://localhost:8000", "/ws": { target: "ws://localhost:8000", ws: true } } },
}));

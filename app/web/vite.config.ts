import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the API runs separately on 8000 and Vite proxies to it, so the browser only ever
// talks to one origin and there is no CORS configuration to get wrong. In production FastAPI
// serves this build directly from app/web/dist.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8000" } },
  test: { environment: "jsdom", setupFiles: ["./src/setupTests.ts"], globals: true },
});

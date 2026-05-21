import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Behind nginx in Docker we serve the built bundle; in `npm run dev` Vite
// proxies /api and /ws to the FastAPI container so the frontend can use
// same-origin URLs.
const API_TARGET = process.env.VITE_API_TARGET ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    proxy: {
      "/api": { target: API_TARGET, changeOrigin: true },
      "/ws": { target: API_TARGET, changeOrigin: true, ws: true },
    },
  },
  preview: {
    host: "0.0.0.0",
    port: 5173,
  },
});

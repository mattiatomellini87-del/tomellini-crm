import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In sviluppo le chiamate /api vanno al backend locale (uvicorn sulla porta 8000).
// In produzione il gestionale è servito dallo stesso backend: stesso indirizzo, niente inoltro.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": process.env.BACKEND_URL ?? "http://localhost:8000",
    },
  },
});

import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// During `npm run dev` the proxy forwards API calls to the FastAPI backend on :8000
// so the React dev server (with hot reload) and the backend can run side by side.
// After `npm run build`, everything is served from the same origin by FastAPI.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/simulate": "http://localhost:8000",
      "/health": "http://localhost:8000",
      "/explain": "http://localhost:8000",
      "/household-range": "http://localhost:8000",
    },
    allowedHosts: ["entrepreneur-overview-ballet-reduction.trycloudflare.com"],
  },
  build: {
    outDir: "../hems-backend/dist",
    emptyOutDir: true,
  },
});

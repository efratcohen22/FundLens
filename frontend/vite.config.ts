import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// The API address is only needed by the dev server. In Docker, nginx does the same job.
const api = process.env.FUNDLENS_API_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { port: 5173, strictPort: true, proxy: { "/api": api } },
  preview: { port: 4173, strictPort: true, proxy: { "/api": api } },
  build: {
    rollupOptions: {
      output: {
        manualChunks: (id) => (id.includes("recharts") || id.includes("d3-") ? "charts" : undefined),
      },
    },
  },
  test: { environment: "jsdom", globals: true, setupFiles: "src/test-setup.ts", css: false },
});

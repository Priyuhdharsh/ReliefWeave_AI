import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the browser talks to this server only. Requests to /api are forwarded
// to the FastAPI backend, so the backend needs no CORS configuration.
// Set VITE_PROXY_TARGET if the backend is not on 127.0.0.1:8000.
const backend = process.env.VITE_PROXY_TARGET || "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: backend,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.js"],
    globals: true,
    css: false,
  },
});

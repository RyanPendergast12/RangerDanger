import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Inlined data: fonts would break the server's default-src 'self' policy.
  build: { assetsInlineLimit: 0 },
  server: { proxy: { "/api": { target: "http://127.0.0.1:8420", ws: true } } },
});

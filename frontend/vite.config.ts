import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: { assetsInlineLimit: 0 }, // the security policy only accepts files
  // In development the API is the one of `docker compose up`, behind the web of the image.
  server: {
    proxy: { "/api": { target: process.env.A4A_API ?? "http://localhost:8080", changeOrigin: false } },
  },
  test: { environment: "jsdom", include: ["src/**/*.test.{ts,tsx}"] },
});

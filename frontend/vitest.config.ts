import path from "node:path";
import { defineConfig } from "vitest/config";

/**
 * Testes unitários do frontend (Vitest).
 *
 * Os testes E2E ficam em `e2e/` e são executados pelo Playwright — por isso
 * são excluídos daqui. O alias `@` espelha o `vite.config.ts`.
 */
export default defineConfig({
  resolve: {
    alias: {
      "@": path.resolve(import.meta.dirname, "./src"),
    },
  },
  test: {
    include: ["src/**/*.test.{ts,tsx}"],
    exclude: ["e2e/**", "node_modules/**", "dist/**"],
  },
});

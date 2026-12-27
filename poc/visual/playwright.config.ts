import { defineConfig } from "@playwright/test";

const python = process.env.PYTHON ?? "python";

/** The real API serves the built viewer: run `npm run build` first. PYTHON names the interpreter with requirements-viewer.txt. */
export default defineConfig({
  testDir: "tests/e2e",
  timeout: 180_000,
  expect: { timeout: 10_000 },
  workers: 2,
  reporter: "list",
  use: { baseURL: "http://127.0.0.1:8766", viewport: { width: 1440, height: 1000 }, locale: "es-PE", timezoneId: "America/Lima" },
  webServer: { command: `${python} -m src.viewer.api --port 8766`, cwd: "../..", url: "http://127.0.0.1:8766/api/v1/contexts", timeout: 60_000 },
});

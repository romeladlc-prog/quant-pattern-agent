import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

const talyx = (file: string) => fileURLToPath(new URL(`./src/vendor/talyx/${file}`, import.meta.url));

export default defineConfig({
  resolve: { alias: { "@talyx/sdk": talyx("sdk.ts"), "@talyx/vocab": talyx("vocab.ts") } },
  server: { proxy: { "/api": "http://127.0.0.1:8765" } },
  test: { include: ["src/**/*.test.ts", "tests/unit/**/*.test.ts"] },
});

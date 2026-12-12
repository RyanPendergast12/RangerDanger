import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig } from "@playwright/test";

const port = Number(process.env.E2E_PORT ?? 8439);
// Workers re-read this file, so the folder travels through the environment instead of being made twice.
const data = (process.env.E2E_DATA ??= mkdtempSync(join(tmpdir(), "rangerdanger-e2e-")));

export default defineConfig({
  testDir: "e2e",
  workers: 1, // the server runs one recording at a time
  timeout: 60_000,
  expect: { timeout: 15_000 },
  reporter: "list",
  use: { baseURL: `http://127.0.0.1:${port}`, viewport: { width: 1440, height: 900 }, locale: "en-US" },
  webServer: {
    command: "uv run rangerdanger serve --no-browser",
    cwd: "../..",
    url: `http://127.0.0.1:${port}/api/status`,
    env: { RANGERDANGER_DATA: data, RANGERDANGER_PORT: String(port) },
    reuseExistingServer: false, // never touch somebody's real recordings
    timeout: 60_000,
  },
});

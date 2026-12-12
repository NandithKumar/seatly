import { defineConfig } from "@playwright/test";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const dataDir = mkdtempSync(join(tmpdir(), "seatly-"));
const baseURL = "http://127.0.0.1:8193";
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  retries: 0,
  timeout: 15000,
  reporter: "list",
  use: {
    baseURL,
    launchOptions: { executablePath: process.env.CHROMIUM_PATH },
    trace: "retain-on-failure",
  },
  webServer: {
    cwd: "..",
    command:
      'python -m backend.server --demo --port 8193 --data "' + dataDir + '"',
    url: baseURL + "/api/config",
    reuseExistingServer: false,
  },
});

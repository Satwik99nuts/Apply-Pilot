import { defineConfig } from "@playwright/test";
import path from "node:path";
import os from "node:os";
import fs from "node:fs";
const personal = !!process.env.APPLYPILOT_REVIEW_HOME;
const home = process.env.APPLYPILOT_REVIEW_HOME || fs.mkdtempSync(
  path.join(os.tmpdir(),"applypilot-e2e-"),
);
const python =
  process.platform === "win32"
    ? "..\\.venv\\Scripts\\python.exe"
    : "../.venv/bin/python";
export default defineConfig({
  testDir: "./e2e",
  outputDir: personal ? path.join(home,"test-results") : undefined,
  testMatch: personal
    ? "**/personal.spec.ts"
    : ["**/workflow.spec.ts", "**/controls.spec.ts"],
  workers: 1,
  retries: 0,
  timeout: 65000,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:3107",
    channel: process.env.PLAYWRIGHT_CHANNEL || "msedge",
    trace: personal ? "off" : "retain-on-failure",
  },
  webServer: [
    {
      command:
        python +
        " -m uvicorn app.main:app --app-dir ../backend --host 127.0.0.1 --port 8107",
      url: "http://127.0.0.1:8107/api/health",
      env: {
        DATABASE_URL: "",
        APPLYPILOT_HOME: home,
        DRY_RUN: "true",
        GMAIL_ENABLED: "false",
        ALLOW_NOTIFICATIONS: "false",
        PERSONAL_REPORTS_SMTP: "false",
        EMBEDDING_MODEL: personal
          ? path.resolve("../data/minilm")
          : path.join(home, "no-model"),
        OLLAMA_MODEL: "",
        LEVER_API_KEY: "",
        ASHBY_API_KEY: "",
        LEVER_APPROVED_BOARD: "",
      },
    },
    {
      command:
        "node node_modules/next/dist/bin/next dev --webpack --hostname 127.0.0.1 -p 3107",
      url: "http://127.0.0.1:3107",
      env: {
        API_ORIGIN: "http://127.0.0.1:8107",
        NEXT_TELEMETRY_DISABLED: "1",
      },
      timeout: 120000,
    },
  ],
});

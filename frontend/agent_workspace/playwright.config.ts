import { defineConfig } from "@playwright/test"; // Run real-browser checks only against the disposable backend.
import { fileURLToPath } from "node:url"; // Resolve the frontend root on Windows and Linux.

const backend: string = process.env.E2E_API_BASE_URL || ""; // The guarded Python runner supplies a temporary loopback server.
if (!backend || new URL(backend).hostname !== "127.0.0.1") throw new Error("Run the browser checks through backend/agent_workspace/helpers/run_langhost_checks.py; a disposable loopback backend is required."); // Never test writes against Render or Supabase.
const port: number = Number(process.env.E2E_FRONTEND_PORT || "5175"); // Keep test Vite separate from daily development.
const frontend: string = `http://127.0.0.1:${port}`; // Match the explicit CORS origin.
export default defineConfig({ // Keep all output inside the frontend agent workspace.
  testDir: "./tests/integration", testMatch: "*.spec.ts", fullyParallel: false, workers: 1, timeout: 180000, retries: 0, // Never retry financial writes blindly.
  outputDir: "./artifacts/playwright", reporter: "list", // Keep disposable screenshots ignored by Git.
  use: { baseURL: frontend, headless: process.env.E2E_HEADED !== "1", browserName: "chromium", trace: "off", screenshot: "only-on-failure", video: "off" }, // Do not save access tokens in network traces.
  webServer: { command: `node node_modules/vite/bin/vite.js --host 127.0.0.1 --port ${port} --strictPort`, cwd: fileURLToPath(new URL("../", import.meta.url)), url: frontend, reuseExistingServer: false, env: { VITE_API_BASE_URL: backend, VITE_AGENT_API_BASE_URL: backend }, stdout: "ignore", stderr: "pipe" }, // Force both API origins to this owned disposable server and reap only this Vite process.
}); // End browser configuration.

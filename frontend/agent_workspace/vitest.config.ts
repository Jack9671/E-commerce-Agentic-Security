import { defineConfig } from "vitest/config"; // Keep test discovery inside the agent workspace.
import react from "@vitejs/plugin-react"; // Compile the existing JSX components.

export default defineConfig({ // Do not load cloud or production environment files.
  plugins: [react()], // Preserve React transformation during component tests.
  test: { environment: "jsdom", include: ["agent_workspace/tests/unit/**/*.test.{ts,tsx}"], clearMocks: true, restoreMocks: true, env: { VITE_API_BASE_URL: "http://127.0.0.1:2024" } }, // Run isolated browser-state checks against mocked transport only.
}); // End test configuration.

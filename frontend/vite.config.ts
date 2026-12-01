import { defineConfig, loadEnv } from "vite"; // Validate deployment settings during the build.
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig(({ command, mode }) => { // Keep local development separate from deployment builds.
  const values: Record<string, string> = loadEnv(mode, process.cwd(), "VITE_"); // Read public frontend settings only.
  const origin: string = process.env.VITE_API_BASE_URL || values.VITE_API_BASE_URL || ""; // Preserve Vercel's injected variable.
  if (command === "build" && (!origin.startsWith("https://") || /https:\/\/(localhost|127\.0\.0\.1)(:|\/|$)/.test(origin) || new URL(origin).pathname !== "/")) throw new Error("Set VITE_API_BASE_URL to the public HTTPS backend origin before a production build."); // Reject missing or localhost deployment targets.
  return { plugins: [react(), tailwindcss()] }; // Preserve the existing React and Tailwind tooling.
}); // End Vite configuration.

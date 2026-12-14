import react from "@vitejs/plugin-react";
import { configDefaults, defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": new URL("./src", import.meta.url).pathname,
    },
  },
  test: {
    env: { VITE_API_BASE_URL: "http://localhost:8080" },
    environment: "jsdom",
    // The build publishes whole skills, with the tests of their own: they are not ours to run.
    exclude: [...configDefaults.exclude, "build/**"],
    fileParallelism: false,
    setupFiles: ["./src/test/setup.ts"],
  },
});

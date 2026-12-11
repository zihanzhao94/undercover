import { defineConfig } from "@playwright/test";

// The end-to-end tests run on their own database and ports, so they never
// touch the development database and give the same result every run.
const API = "http://127.0.0.1:8011";
const DASHBOARD = "http://localhost:5181";

export default defineConfig({
  testDir: "e2e",
  outputDir: "e2e/test-results",
  reporter: "list",
  use: { baseURL: DASHBOARD },
  webServer: [
    {
      command:
        "uv run -m backend.seed && uv run -m uvicorn backend.main:app --port 8011",
      url: `${API}/api/health`,
      reuseExistingServer: false,
      env: { UNDERCOVER_DB: "e2e/e2e.db" },
    },
    {
      command: "npx vite dashboard --port 5181 --strictPort",
      url: DASHBOARD,
      reuseExistingServer: false,
      env: { UNDERCOVER_API: API },
    },
  ],
});

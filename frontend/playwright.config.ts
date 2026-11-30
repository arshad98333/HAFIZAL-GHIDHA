import { defineConfig, devices } from "@playwright/test";

const python = process.env.EVAL_PYTHON || (process.platform === "win32" ? "venv/Scripts/python.exe" : "python");

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 30_000,
  reporter: [["list"], ["json", { outputFile: "test-results/results.json" }], ["html", { open: "never" }]],
  use: { baseURL: "http://127.0.0.1:4173", trace: "retain-on-failure", screenshot: "only-on-failure" },
  projects: [
    { name: "desktop-chromium", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile-chromium", use: { ...devices["Pixel 7"] } },
  ],
  webServer: [
    {
      command: `"${python}" -m uvicorn evals.server:create_eval_app --factory --host 127.0.0.1 --port 8099`,
      cwd: "..", url: "http://127.0.0.1:8099/", reuseExistingServer: false,
    },
    {
      command: "npm run dev -- --host 127.0.0.1 --port 4173 --strictPort",
      url: "http://127.0.0.1:4173", reuseExistingServer: false,
      env: { VITE_API_BASE_URL: "/api", VITE_API_PROXY_TARGET: "http://127.0.0.1:8099" },
    },
  ],
});

import path from "node:path";
import { defineConfig, devices } from "@playwright/test";

const e2eData = path.resolve(".e2e-data");
const condaEnv = process.env.ARMCANVAS_CONDA_ENV ?? "armcanvas";

if (!/^[A-Za-z0-9_-]+$/.test(condaEnv)) {
  throw new Error("ARMCANVAS_CONDA_ENV 只能包含字母、数字、下划线和短横线");
}

const apiCommand = process.env.ARMCANVAS_API_COMMAND ?? `conda run -n ${condaEnv} armcanvas-api`;

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  retries: 0,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: "http://127.0.0.1:5173",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      command: apiCommand,
      url: "http://127.0.0.1:8000/api/v1/health",
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        ARMCANVAS_DATA_HOME: e2eData,
        ARMCANVAS_CACHE_HOME: path.join(e2eData, "cache"),
        ARMCANVAS_CONFIG_HOME: path.join(e2eData, "config"),
      },
    },
    {
      command: "npm run dev",
      url: "http://127.0.0.1:5173",
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        NODE_ENV: "development",
      },
    },
  ],
});

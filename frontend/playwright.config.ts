import { defineConfig } from "@playwright/test";

/** Against the whole service, that must be running with the runs of e2e/fixtures imported (see README.md). */
export default defineConfig({
  testDir: "e2e",
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: process.env.A4A_WEB ?? "http://localhost:8080",
    launchOptions: { executablePath: process.env.A4A_CHROME || undefined },
    trace: "retain-on-failure",
  },
});

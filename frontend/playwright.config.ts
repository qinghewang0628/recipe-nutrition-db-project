import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  timeout: 40000,
  workers: 1,
  use: {
    baseURL: process.env.APP_URL || "http://127.0.0.1:8503/ui/",
    channel:
      process.env.BROWSER_CHANNEL ||
      (process.platform === "win32" ? "msedge" : "chromium"),
    headless: true,
    viewport: { width: 1440, height: 1000 },
  },
  reporter: [["list"], ["json", { outputFile: "test-results/results.json" }]],
});

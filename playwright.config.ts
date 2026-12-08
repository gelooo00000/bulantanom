import { defineConfig, devices } from "@playwright/test";

import { BACKEND_PORT, FRONTEND_PORT, FRONTEND_URL } from "./e2e/paths.mjs";

/**
 * End-to-end tests: a real browser against the real Next.js frontend and
 * Django API, on a throwaway SQLite database (see e2e/start-backend.mjs).
 *
 *   npm run test:e2e          run every test
 *   npm run test:e2e:ui       Playwright's UI, to watch and debug them
 *
 * One worker, because BulanTanom allows one session per account: two tests
 * signing in as the same Farmer at once would sign each other out.
 */
const CI = !!process.env.CI;
// E2E_EVIDENCE=1 (npm run test:e2e:evidence) screenshots every test, passed
// or failed, for the test evidence in the capstone documents.
const EVIDENCE = !!process.env.E2E_EVIDENCE;

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  forbidOnly: CI,
  retries: CI ? 1 : 0,
  timeout: 60_000,
  expect: { timeout: 15_000 },
  reporter: CI ? [["github"], ["html", { open: "never" }]] : [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: FRONTEND_URL,
    // The users are in Bulan, Sorsogon, whatever machine runs the tests.
    timezoneId: "Asia/Manila",
    trace: EVIDENCE ? "on" : "retain-on-failure",
    screenshot: EVIDENCE ? { mode: "on", fullPage: true } : "only-on-failure",
    video: "retain-on-failure",
  },
  projects: [
    // Signs each role in once on a new browser and saves its trusted-device
    // cookie, so the other tests skip the emailed code.
    { name: "setup", testMatch: /auth\.setup\.ts/ },
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
      dependencies: ["setup"],
    },
    {
      // Farmers mostly use their phones.
      name: "mobile",
      use: { ...devices["Pixel 7"] },
      dependencies: ["setup"],
      testMatch: /farmer\.spec\.ts/,
    },
  ],
  webServer: [
    {
      command: "node e2e/start-backend.mjs",
      url: `http://127.0.0.1:${BACKEND_PORT}/api/weather/`,
      // A fresh, seeded database every run.
      reuseExistingServer: false,
      timeout: 180_000,
      stdout: "ignore",
      // E2E_LOGS=1 shows the API log, for debugging a failing test.
      stderr: process.env.E2E_LOGS ? "pipe" : "ignore",
    },
    {
      // The production build, as on Render. `next dev` starts sooner
      // (E2E_DEV=1) but reloads a page the first time it compiles it, and a
      // reload in the middle of a session refresh can sign the test out.
      command: process.env.E2E_DEV
        ? `npx next dev --port ${FRONTEND_PORT}`
        : `npx next build && npx next start --port ${FRONTEND_PORT}`,
      url: FRONTEND_URL,
      reuseExistingServer: !CI,
      timeout: 300_000,
      env: { NEXT_PUBLIC_API_URL: `http://127.0.0.1:${BACKEND_PORT}/api` },
    },
  ],
});

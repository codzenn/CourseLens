import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:3101",
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: {
    command: "npm run dev -- --hostname 127.0.0.1 --port 3101",
    url: "http://127.0.0.1:3101",
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
    env: {
      AUTH_URL: "http://127.0.0.1:3101",
      AUTH_SECRET: "playwright-only-secret-that-is-never-deployed",
      OIDC_ISSUER: "https://identity.example.test/",
      OIDC_CLIENT_ID: "playwright-client",
      OIDC_CLIENT_SECRET: "playwright-client-secret",
      OIDC_AUDIENCE: "courselens-api",
      COURSELENS_E2E_TEST_MODE: "true",
      COURSELENS_API_URL: "http://127.0.0.1:8000",
    },
  },
});

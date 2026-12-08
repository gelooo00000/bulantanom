// Shared by playwright.config.ts, start-backend.mjs and the tests. Playwright
// loads this as CommonJS, where import.meta does not exist, so paths are taken
// from the repository root: the folder every `npm run test:e2e` starts in.
import path from "node:path";

// Ports of their own, so a normal `npm run dev` on 3000/8000 can keep running.
export const BACKEND_PORT = 8100;
export const FRONTEND_PORT = 3100;
export const FRONTEND_URL = `http://localhost:${FRONTEND_PORT}`;

export const E2E_DIR = path.resolve(".e2e");
export const EMAIL_DIR = path.join(E2E_DIR, "emails");
export const STATE_DIR = path.join(E2E_DIR, "state");
export const SEED_FILE = path.join(E2E_DIR, "seed.json");

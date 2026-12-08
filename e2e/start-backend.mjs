/**
 * Starts the Django API for the Playwright run (playwright.config.ts).
 *
 * Every run gets a brand-new SQLite database in .e2e/, seeded with the
 * accounts in backend/accounts/management/commands/seed_e2e.py, so the tests
 * never touch the MySQL or Neon data. Emails are written as files to
 * .e2e/emails/, where the tests read the sign-in codes from.
 */
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, rmSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { BACKEND_PORT, E2E_DIR, EMAIL_DIR, FRONTEND_URL, SEED_FILE } from "./paths.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const backend = path.join(root, "backend");

function findPython() {
  if (process.env.E2E_PYTHON) return process.env.E2E_PYTHON;
  for (const candidate of [".venv/Scripts/python.exe", ".venv/bin/python"]) {
    const full = path.join(backend, candidate);
    if (existsSync(full)) return full;
  }
  return "python";
}

rmSync(E2E_DIR, { recursive: true, force: true });
mkdirSync(EMAIL_DIR, { recursive: true });

// Set here, so they win over anything in backend/.env (load_dotenv never
// overrides a variable that is already set, even to an empty value).
const env = {
  ...process.env,
  DB_ENGINE: "sqlite",
  DB_NAME: path.join(E2E_DIR, "db.sqlite3"),
  DJANGO_SECRET_KEY: "e2e-only-not-a-real-secret-e2e-only-not-a-real-secret",
  DJANGO_DEBUG: "True",
  DJANGO_ALLOWED_HOSTS: "localhost,127.0.0.1",
  CORS_ALLOWED_ORIGINS: FRONTEND_URL,
  FRONTEND_URL,
  REFRESH_COOKIE_SECURE: "False",
  REFRESH_COOKIE_SAMESITE: "Lax",
  // The load test (quality/load-test.js) turns it off: its users sign in
  // through the API, with no inbox to read a code from.
  NEW_DEVICE_CHECK: process.env.E2E_NEW_DEVICE_CHECK ?? "True",
  EMAIL_HOST: "",
  EMAIL_BACKEND: "django.core.mail.backends.filebased.EmailBackend",
  EMAIL_FILE_PATH: EMAIL_DIR,
  // Test addresses are @example.com, a domain that takes no mail.
  EMAIL_DOMAIN_CHECK: "False",
  // No real AI, photo storage, jobs or proxy secret during the run.
  GEMINI_API_KEY: "",
  CLOUDINARY_URL: "",
  AWS_STORAGE_BUCKET_NAME: "",
  DAILY_JOBS_SECRET: "",
  API_PROXY_SECRET: "",
  PYTHONUNBUFFERED: "1",
};

const python = findPython();
const run = (...args) => {
  const result = spawnSync(python, ["manage.py", ...args], { cwd: backend, env, stdio: "inherit" });
  if (result.status !== 0) process.exit(result.status ?? 1);
};

run("migrate", "--noinput");
run("createcachetable");
run("seed_e2e", "--output", SEED_FILE);

// E2E_GUNICORN=1 (Linux and macOS only) serves the API the way production
// does (backend/Dockerfile), for the load test; otherwise Django's own server.
const server = process.env.E2E_GUNICORN
  ? spawn(
      python,
      [
        "-m", "gunicorn", "config.wsgi:application",
        "--bind", `127.0.0.1:${BACKEND_PORT}`,
        "--workers", "2", "--worker-class", "gthread", "--threads", "4", "--timeout", "180",
      ],
      { cwd: backend, env, stdio: "inherit" },
    )
  : spawn(python, ["manage.py", "runserver", `127.0.0.1:${BACKEND_PORT}`, "--noreload"], {
      cwd: backend,
      env,
      stdio: "inherit",
    });
server.on("exit", (code) => process.exit(code ?? 0));
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => server.kill(signal));

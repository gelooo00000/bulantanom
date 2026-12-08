import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";

import { expect, test, type Browser, type Page } from "@playwright/test";

import { EMAIL_DIR, SEED_FILE, STATE_DIR } from "./paths.mjs";

export type Role = "farmer" | "lgu" | "admin";

/** The accounts seed_e2e creates; every one has the same password. */
export const ACCOUNTS = {
  admin: { email: "e2e-admin@example.com", firstName: "Ana" },
  lgu: { email: "e2e-lgu@example.com", firstName: "Lito" },
  farmer: { email: "e2e-farmer@example.com", firstName: "Juan" },
  otherFarmer: { email: "e2e-other-farmer@example.com", firstName: "Maria" },
  throttle: { email: "e2e-throttle@example.com", firstName: "Pedro" },
} as const;

export const DASHBOARD: Record<Role, RegExp> = {
  farmer: /\/farmer\/dashboard/,
  lgu: /\/lgu\/analytics/,
  admin: /\/admin/,
};

const LOGIN_API: Record<Role, string> = {
  farmer: "/api/auth/farmer/login/",
  lgu: "/api/auth/lgu/login/",
  admin: "/api/auth/admin/login/",
};

export function seed(): { password: string; otherFarmerPlantId: number } {
  return JSON.parse(readFileSync(SEED_FILE, "utf-8"));
}

/** The saved browser state (trusted-device cookie) for a role. */
export function statePath(role: Role) {
  return path.join(STATE_DIR, `${role}.json`);
}

/**
 * The newest email to `to` whose subject matches, written after `since`
 * (Django's file-based backend in .e2e/emails). Waits for it to arrive.
 */
export async function waitForEmail(to: string, subject: RegExp, since: number) {
  let found: string | undefined;
  await expect
    .poll(
      () => {
        if (!existsSync(EMAIL_DIR)) return undefined;
        const files = readdirSync(EMAIL_DIR)
          .map((name) => path.join(EMAIL_DIR, name))
          .filter((file) => statSync(file).mtimeMs >= since - 1000)
          .sort((a, b) => statSync(b).mtimeMs - statSync(a).mtimeMs);
        for (const file of files) {
          // One file can hold several messages, split by a line of dashes.
          const messages = readFileSync(file, "utf-8")
            .split(/^-{79}$/m)
            .map(decodeQuotedPrintable)
            .reverse();
          found = messages.find(
            (message) =>
              new RegExp(`^To: .*${escape(to)}`, "mi").test(message) &&
              subject.test(message.match(/^Subject: (.*)$/m)?.[1] ?? ""),
          );
          if (found) return true;
        }
        return undefined;
      },
      { message: `an email to ${to} matching ${subject}`, timeout: 20_000 },
    )
    .toBe(true);
  return found!;
}

/** The 6-digit code in the newest sign-in code email to `to`. */
export async function loginCode(to: string, since: number) {
  const email = await waitForEmail(to, /is your BulanTanom sign-in code/, since);
  return email.match(/^Subject: (\d{6}) /m)![1];
}

/**
 * Django writes long emails quoted-printable: "=" as "=3D" and long lines
 * wrapped with a trailing "=". Undone so links can be read whole.
 */
function decodeQuotedPrintable(message: string) {
  return message
    .replace(/=\r?\n/g, "")
    .replace(/=([0-9A-F]{2})/g, (_, hex: string) => String.fromCharCode(parseInt(hex, 16)));
}

function escape(text: string) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** Opens the sign-in page for a role. */
export async function openLogin(page: Page, role: Role) {
  await page.goto(role === "farmer" ? "/login" : `/login?role=${role}`);
  await expect(page.getByLabel("Email")).toBeVisible();
}

/**
 * Signs in through the sign-in screen. On a browser the account has not used
 * before, it reads the emailed code and types it in, as a person would.
 */
export async function signInWithForm(page: Page, role: Role, email: string, password: string) {
  await openLogin(page, role);
  const since = Date.now();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign In" }).click();

  const codeField = page.getByLabel("Verification code");
  const dashboard = page.waitForURL(DASHBOARD[role], { timeout: 30_000 });
  const askedForCode = await Promise.race([
    codeField.waitFor({ timeout: 30_000 }).then(() => true),
    dashboard.then(() => false),
  ]);
  if (askedForCode) {
    await codeField.fill(await loginCode(email, since));
    await page.getByRole("button", { name: "Verify and continue" }).click();
  }
  // Farmers and Officers see a 5-second "Preparing your dashboard" screen.
  await page.waitForURL(DASHBOARD[role], { timeout: 30_000 });
}

/** The signed-in layout is showing: its Log out button, or a phone's More menu. */
export async function expectSignedIn(page: Page) {
  const logOutButton = page.getByRole("button", { name: "Log out" }).filter({ visible: true });
  const more = page.getByRole("button", { name: "More" }).filter({ visible: true });
  await expect(logOutButton.or(more).first()).toBeVisible();
}

/** Logs out from the side menu (desktop) or the bottom bar's More menu (phone). */
export async function logOut(page: Page) {
  await expectSignedIn(page);
  const logOutButton = page.getByRole("button", { name: "Log out" }).filter({ visible: true });
  if ((await logOutButton.count()) > 0) return logOutButton.first().click();
  // On a phone, Log out is the last item of the bottom bar's More menu.
  await page.getByRole("button", { name: "More" }).filter({ visible: true }).first().click();
  await page.getByRole("menuitem", { name: "Log out" }).click();
}

/**
 * Signs in through the API with the browser's own cookies, which is fast and
 * skips the 5-second loading screen. The context must already trust this
 * device (the saved state from auth.setup.ts), or the API asks for a code.
 *
 * The app restores a session only in a tab that holds one (src/lib/auth/
 * tab-session.ts), so the tab is marked the way a real sign-in marks it.
 * The mark is set on the favicon, where none of the app runs: set on an app
 * page, that page's own start-up could begin a session refresh which the
 * next navigation cuts off after the API rotated the cookie, leaving the
 * browser holding a retired one.
 */
export async function signInWithApi(page: Page, role: Role, email: string) {
  // The saved state may hold an older, since-rotated refresh cookie; sent
  // next to the new one, the API would read the old one and refuse it.
  await page.context().clearCookies({ name: "bulantanom_refresh_token" });
  const response = await page.request.post(LOGIN_API[role], {
    data: { email, password: seed().password },
  });
  expect(response.status(), await response.text()).toBe(200);
  await page.goto("/favicon.ico");
  await page.evaluate(() => sessionStorage.setItem("bulantanom_tab_signed_in", "1"));
}

/** A new page in a browser that already trusts this device, signed in as `role`. */
export async function signedInPage(browser: Browser, role: Role, email = ACCOUNTS[role].email) {
  const context = await browser.newContext({
    ...test.info().project.use,
    storageState: statePath(role),
  });
  const page = await context.newPage();
  await signInWithApi(page, role, email);
  return page;
}

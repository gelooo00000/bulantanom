import { expect, test } from "@playwright/test";

import { ACCOUNTS, DASHBOARD, expectSignedIn, openLogin, seed, signedInPage } from "./helpers";

/**
 * Security checks through the real browser and API: who may see what, and
 * the limit on password guessing.
 */

test("a signed-out visitor cannot open any dashboard", async ({ page }) => {
  for (const path of ["/farmer/dashboard", "/lgu/analytics", "/admin"]) {
    await page.goto(path);
    await expect(page).not.toHaveURL(new RegExp(path.replace("/", "\\/")));
  }
});

test("a wrong password is refused without saying which part was wrong", async ({ page }) => {
  await openLogin(page, "farmer");
  await page.getByLabel("Email").fill(ACCOUNTS.otherFarmer.email);
  await page.getByLabel("Password", { exact: true }).fill("not-the-password");
  await page.getByRole("button", { name: "Sign In" }).click();

  await expect(page.getByText("Invalid email or password.")).toBeVisible();
  await expect(page).toHaveURL(/\/login/);
});

test("a farmer cannot sign in on the LGU or Admin sign-in", async ({ page }) => {
  for (const role of ["lgu", "admin"] as const) {
    await openLogin(page, role);
    await page.getByLabel("Email").fill(ACCOUNTS.otherFarmer.email);
    await page.getByLabel("Password", { exact: true }).fill(seed().password);
    await page.getByRole("button", { name: "Sign In" }).click();
    await expect(page.getByText("This account is not registered for this sign-in option.")).toBeVisible();
    await expect(page).not.toHaveURL(DASHBOARD[role]);
  }
});

test("password guessing is stopped after 5 tries a minute", async ({ page }) => {
  await openLogin(page, "farmer");
  await page.getByLabel("Email").fill(ACCOUNTS.throttle.email);
  for (let attempt = 1; attempt <= 5; attempt++) {
    await page.getByLabel("Password", { exact: true }).fill(`wrong-guess-${attempt}`);
    await page.getByRole("button", { name: "Sign In" }).click();
    await expect(page.getByText("Invalid email or password.")).toBeVisible();
  }

  // The 6th try is refused even with the right password.
  await page.getByLabel("Password", { exact: true }).fill(seed().password);
  await page.getByRole("button", { name: "Sign In" }).click();
  await expect(page.getByText(/too many/i)).toBeVisible();
  await expect(page).toHaveURL(/\/login/);
});

test("a farmer is kept out of the LGU and Admin pages and APIs", async ({ browser }) => {
  const page = await signedInPage(browser, "farmer");

  await page.goto("/farmer/dashboard");
  await expectSignedIn(page);

  // Pages: sent back to their own dashboard.
  for (const path of ["/lgu/analytics", "/admin"]) {
    await page.goto(path);
    await expect(page).toHaveURL(DASHBOARD.farmer);
  }

  // APIs: refused outright, whatever the page shows.
  const token = await accessToken(page);
  for (const path of ["/api/admin/users/", "/api/lgu/plants/"]) {
    const response = await page.request.get(path, { headers: { Authorization: `Bearer ${token}` } });
    expect(response.status(), path).toBe(403);
  }

  // Another farmer's plant does not exist as far as this farmer can tell.
  const plant = await page.request.get(`/api/farmer/plants/${seed().otherFarmerPlantId}/`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  expect(plant.status()).toBe(404);

  await page.context().close();
});

test("signing in on a second device signs the first one out", async ({ browser }) => {
  const first = await signedInPage(browser, "lgu");
  await first.goto("/lgu/analytics");
  await expectSignedIn(first);

  const second = await signedInPage(browser, "lgu");
  await second.goto("/lgu/analytics");
  await expectSignedIn(second);

  // The first device's session is no longer accepted, and it says why.
  await first.reload();
  await expect(first).toHaveURL(/\/login/);
  await expect(first.getByText(/signed in on another device/)).toBeVisible();

  await first.context().close();
  await second.context().close();
});

/** A fresh access token from the browser's refresh cookie, as the app gets one. */
async function accessToken(page: import("@playwright/test").Page) {
  const response = await page.request.post("/api/auth/refresh/");
  expect(response.status()).toBe(200);
  return (await response.json()).access as string;
}

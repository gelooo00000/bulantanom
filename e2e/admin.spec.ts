import { expect, test } from "@playwright/test";

import { seed, signedInPage, signInWithForm, waitForEmail } from "./helpers";

/**
 * The whole way a Farmer account comes to exist: an Admin creates it, the
 * Farmer opens the emailed link and chooses a password, then signs in on
 * their own phone (a new device, so with the emailed code too).
 */
test("an admin creates a farmer, who sets a password from the email and signs in", async ({
  browser,
}) => {
  const email = `e2e-new-${Date.now()}@example.com`;
  const password = "New-Farmer-Pass-2026!";

  // --- Admin ---------------------------------------------------------------
  const admin = await signedInPage(browser, "admin");
  await admin.goto("/admin");
  await admin.getByRole("button", { name: "Create Farmer" }).first().click();

  const dialog = admin.getByRole("dialog");
  await dialog.getByLabel("First name").fill("Rosa");
  await dialog.getByLabel(/Last name/).fill("Bago");
  await dialog.getByLabel("Email").fill(email);
  const since = Date.now();
  await dialog.getByRole("button", { name: "Create Farmer" }).click();

  await expect(admin.getByText(`Farmer account created for Rosa Bago.`)).toBeVisible();
  await expect(admin.getByText(email).first()).toBeVisible();
  await admin.context().close();

  // --- The new Farmer, on another device -------------------------------------
  const invite = await waitForEmail(email, /Set your BulanTanom password/, since);
  const link = invite.match(/https?:\/\/\S+\/set-password\?uid=[^&\s]+&token=[^\s"<]+/)![0];

  const farmerContext = await browser.newContext({ ...test.info().project.use });
  const farmer = await farmerContext.newPage();
  await farmer.goto(new URL(link).pathname + new URL(link).search);

  await expect(farmer.getByLabel("Email")).toHaveValue(email);
  await farmer.getByLabel("Password", { exact: true }).fill(password);
  await farmer.getByLabel("Confirm password").fill(password);
  await farmer.getByRole("button", { name: "Save password" }).click();

  await farmer.waitForURL(/\/login\?role=farmer&password_set=1/);
  await expect(farmer.getByText("Your password is set.")).toBeVisible();

  await signInWithForm(farmer, "farmer", email, password);
  await expect(farmer.getByRole("heading", { name: "Welcome, Rosa." })).toBeVisible();
  await farmerContext.close();
});

test("the admin console lists every seeded account", async ({ browser }) => {
  const admin = await signedInPage(browser, "admin");
  await admin.goto("/admin");
  await admin.getByRole("button", { name: /All accounts/ }).click();
  for (const email of ["e2e-farmer@example.com", "e2e-lgu@example.com"]) {
    await expect(admin.getByText(email).first()).toBeVisible();
  }
  // The password used everywhere in the seed never appears on the page.
  await expect(admin.getByText(seed().password)).toHaveCount(0);
  await admin.context().close();
});

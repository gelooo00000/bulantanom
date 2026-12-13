import { expect, test, type Page } from "@playwright/test";

import { ACCOUNTS, logOut, signedInPage } from "./helpers";

/**
 * A Farmer's day, in order: open the dashboard, add a plant, find it in My
 * Plants, see that a just-planted crop is not assessed yet, and log out.
 *
 * Runs on a desktop browser and on a phone (the "mobile" project). The steps
 * share one signed-in page, because each sign-in signs the account out
 * everywhere else and counts towards the 5-a-minute sign-in limit.
 */
test.describe.configure({ mode: "serial" });

let page: Page;
let plantId: string;

// Java Plum has no varieties on file, so the form needs only crop and date.
const CROP = { id: "java-plum", name: "Java Plum (Duhat)" };

test.beforeAll(async ({ browser }) => {
  page = await signedInPage(browser, "farmer");
});

test.afterAll(async () => {
  await page?.context().close();
});

test("the dashboard greets the farmer by name", async () => {
  await page.goto("/farmer/dashboard");
  await expect(page).toHaveURL(/\/farmer\/dashboard/);
  await expect(
    page.getByRole("heading", { name: `Welcome, ${ACCOUNTS.farmer.firstName}.` }),
  ).toBeVisible();
});

test("adds a plant and finds it in My Plants", async () => {
  // A different day per project, so the phone run is not a duplicate of the
  // desktop one (the form would warn about a repeat).
  const daysAhead = test.info().project.name === "mobile" ? 2 : 1;
  // The farm's calendar day (Manila), not the test machine's: on a UTC
  // machine "tomorrow" can already be today in Bulan, and the plant would
  // be assessable at once. en-CA formats as YYYY-MM-DD.
  const iso = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Manila" }).format(
    new Date(Date.now() + daysAhead * 24 * 60 * 60 * 1000),
  );

  // The dashboard's crop suggestions link here with the crop and day filled in.
  await page.goto(`/farmer/plants/new?crop=${CROP.id}&date=${iso}`);
  await expect(page.getByRole("heading", { name: "Add a Plant" })).toBeVisible();
  await page.getByRole("button", { name: "Continue" }).click();

  // Review step: the harvest window always comes from Django's crop table,
  // and with no Gemini key the AI guidance says it is unavailable.
  await expect(page.getByText(/Crop intelligence is unavailable/)).toBeVisible();
  await page.getByRole("button", { name: "Add Plant" }).click();

  await page.waitForURL(/\/farmer\/plants\?added=\d+/);
  plantId = new URL(page.url()).searchParams.get("added")!;
  await expect(page.getByText(`${CROP.name} was added successfully.`)).toBeVisible();
});

test("a plant planned for a later day cannot be assessed yet", async () => {
  await page.goto(`/farmer/plants/${plantId}/assessment`);
  await expect(page.getByRole("heading", { name: "Not planted yet" })).toBeVisible();
  await expect(page.getByText(`${CROP.name} is planned for`)).toBeVisible();
});

test("a harvested plant moves to the Archive and stays viewable", async () => {
  // Seeded with its harvest window open (seed_e2e), one per project.
  const name = `E2E Harvest ${test.info().project.name}`;
  await page.goto("/farmer/harvest");
  const card = page.locator("[data-slot='card']").filter({ hasText: name });
  await card.getByRole("button", { name: "Mark as harvested" }).click();

  const report = page.getByRole("dialog");
  await expect(report.getByText("Harvest report")).toBeVisible();
  await report.getByRole("button", { name: "Good", exact: true }).click();
  await report.getByRole("button", { name: "Healthy", exact: true }).click();
  await report.getByRole("button", { name: "Yes", exact: true }).click();
  await report.getByRole("button", { name: "Save and mark harvested" }).click();

  await expect(page.getByText("Successfully harvested!")).toBeVisible();
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByText(`${name} was harvested and moved to the Archive.`)).toBeVisible();

  // Gone from the active list, and in the Archive with its report.
  await expect(card).toHaveCount(0);
  await page.getByRole("button", { name: /^Archive/ }).click();
  const archived = page.locator("[data-slot='card']").filter({ hasText: name });
  await expect(archived).toBeVisible();
  await expect(archived.getByText(/Harvested on/)).toBeVisible();

  // Still there after a reload: it was saved, not just moved on screen.
  await page.reload();
  await page.getByRole("button", { name: /^Archive/ }).click();
  await expect(page.locator("[data-slot='card']").filter({ hasText: name })).toBeVisible();
});

test("logging out ends the session", async () => {
  await page.goto("/farmer/dashboard");
  await logOut(page);
  await expect(page).not.toHaveURL(/\/farmer\//);

  // The dashboard is closed to a signed-out visitor.
  await page.goto("/farmer/dashboard");
  await expect(page).not.toHaveURL(/\/farmer\//);
});

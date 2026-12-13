import { expect, test, type Page } from "@playwright/test";

import { signedInPage } from "./helpers";

/** An LGU Officer follows the farm: the analytics, the farmers and the plants. */
test.describe.configure({ mode: "serial" });

let page: Page;

test.beforeAll(async ({ browser }) => {
  page = await signedInPage(browser, "lgu");
});

test.afterAll(async () => {
  await page?.context().close();
});

test("the analytics dashboard opens", async () => {
  await page.goto("/lgu/analytics");
  await expect(page).toHaveURL(/\/lgu\/analytics/);
  await expect(page.getByRole("heading").first()).toBeVisible();
});

test("the farmer directory finds a farmer by name", async () => {
  await page.goto("/lgu/farmers");
  await expect(page.getByRole("heading", { name: "Farmers" })).toBeVisible();

  await page.getByLabel("Search farmers by name or email").fill("Maria");
  await expect(page.getByText("Maria Neighbor").first()).toBeVisible();
  await expect(page.getByText("Pedro Guesser")).toHaveCount(0);
});

test("a farmer's harvested plant is in the LGU's harvest Archive", async () => {
  // Harvested by the farmer spec, which runs before this one.
  const name = `E2E Harvest ${test.info().project.name}`;
  await page.goto("/lgu/harvest");
  await page.getByRole("tab", { name: /Archive/ }).click();
  await expect(page.getByText(name, { exact: true })).toBeVisible();
});

test("the plants page shows the farm's plants", async () => {
  await page.goto("/lgu/plants");
  // Maria's plant from the seed; the crop list starts with Avocado.
  await expect(page.getByText(/Avocado/).first()).toBeVisible();
});

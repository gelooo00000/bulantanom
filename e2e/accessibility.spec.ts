import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

import { signedInPage, type Role } from "./helpers";

/**
 * Accessibility (ISO 25010 interaction capability): each main page, signed out
 * and as each role, checked by axe-core against WCAG 2.1 levels A and AA. The
 * full axe results are attached to each test in the HTML report.
 */
test.describe.configure({ mode: "default" });

const WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"];

/** Waits out the entrance animations: a half-faded text fails contrast. */
async function settle(page: Page) {
  await page.waitForLoadState("networkidle");
  await page.waitForFunction(() =>
    document
      .getAnimations()
      .filter((a) => a.effect?.getComputedTiming().iterations !== Infinity)
      .every((a) => a.playState !== "running"),
  );
}

async function expectAccessible(page: Page, path: string) {
  // The first-visit splash would cover the page being checked.
  await page.addInitScript(() => sessionStorage.setItem("bulantanom-splash-seen", "1"));
  await page.goto(path);
  await settle(page);

  const results = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  await test.info().attach(`axe ${path}`, {
    body: JSON.stringify(results, null, 2),
    contentType: "application/json",
  });

  const problems = results.violations.map(
    (v) =>
      `${v.impact} ${v.id}: ${v.help} (${v.nodes.length}x)\n` +
      v.nodes
        .map(
          (n) =>
            `    ${n.target.join(" ")}  ${n.failureSummary?.split("\n")[1]?.trim() ?? ""}\n` +
            `      ${n.html.replace(/\s+/g, " ").slice(0, 200)}`,
        )
        .join("\n"),
  );
  expect(problems, `WCAG 2.1 AA problems on ${path}`).toEqual([]);
}

test.describe("signed out", () => {
  for (const path of ["/", "/login", "/login?role=lgu", "/login?role=admin", "/forgot-password"]) {
    test(`${path} meets WCAG 2.1 AA`, async ({ page }) => {
      await expectAccessible(page, path);
    });
  }
});

const SIGNED_IN: Record<Role, string[]> = {
  farmer: ["/farmer/dashboard", "/farmer/plants", "/farmer/plants/new"],
  lgu: ["/lgu/analytics", "/lgu/farmers", "/lgu/plants"],
  admin: ["/admin"],
};

for (const [role, paths] of Object.entries(SIGNED_IN) as [Role, string[]][]) {
  test.describe(`signed in as ${role}`, () => {
    let page: Page;
    test.beforeAll(async ({ browser }) => {
      page = await signedInPage(browser, role);
    });
    test.afterAll(async () => {
      await page?.context().close();
    });
    for (const path of paths) {
      test(`${path} meets WCAG 2.1 AA`, async () => {
        await expectAccessible(page, path);
      });
    }
  });
}

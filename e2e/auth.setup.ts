import { expect, test as setup } from "@playwright/test";

import { ACCOUNTS, expectSignedIn, seed, signInWithForm, statePath, type Role } from "./helpers";

/**
 * The new-device check, end to end, for every role: the right password on a
 * browser the account has never used asks for the code emailed to it, and
 * the code finishes the sign-in. The trusted-device cookie that results is
 * saved for the other tests.
 */
for (const role of ["farmer", "lgu", "admin"] as const satisfies Role[]) {
  setup(`a ${role} signs in on a new device with the emailed code`, async ({ page }) => {
    await signInWithForm(page, role, ACCOUNTS[role].email, seed().password);
    await expectSignedIn(page);
    const cookies = await page.context().cookies();
    expect(cookies.map((cookie) => cookie.name)).toContain("bulantanom_device");

    await page.context().storageState({ path: statePath(role) });
  });
}

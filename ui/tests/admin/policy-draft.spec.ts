import { test, expect } from "@playwright/test";

test("policy editor role selector", async ({ page }) => {
  await page.goto("/admin/policies");
  await page.goto("/admin");
  await expect(page.getByText("Admin")).toBeVisible();
  const roleSelect = page.locator("select");
  await roleSelect.selectOption("editor");
  await page.goto("/admin/policies/new");
  await expect(page.getByPlaceholder("Policy name")).toBeVisible();
});

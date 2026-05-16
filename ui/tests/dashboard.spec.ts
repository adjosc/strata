import { test, expect } from "@playwright/test";

test("dashboard loads", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
});

test("traces list navigates", async ({ page }) => {
  await page.goto("/traces");
  await expect(page.getByRole("heading", { name: "Traces" })).toBeVisible();
});

test("admin policies page", async ({ page }) => {
  await page.goto("/admin/policies");
  await expect(page.getByText("Policies")).toBeVisible();
});

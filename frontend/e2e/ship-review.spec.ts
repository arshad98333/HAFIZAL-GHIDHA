import { test, expect } from "@playwright/test";
import { parseReadings } from "../src/lib/readings";

test("temperature parser ignores empty fields but preserves real zero readings", () => {
  for (const text of ["3.2, 3.5,", ",3.2,, 3.5", " 3.2 3.5 ", "،3.2،3.5،"]) {
    expect(parseReadings(text)).toEqual([3.2, 3.5]);
  }
  expect(parseReadings(" , ، \n")).toEqual([]);
  expect(parseReadings("-18, 0, -20,")).toEqual([-18, 0, -20]);
  expect(parseReadings("NaN, Infinity, nope").every((v) => !Number.isFinite(v))).toBe(true);
});

test("frozen case creation sends no invented reading and rejects invalid input", async ({ page }) => {
  await page.goto("/cases");
  await page.getByRole("combobox", { name: "Product", exact: true }).selectOption("frozen_goods");
  const readings = page.getByLabel("Temperatures, separated by commas");
  await readings.fill("-20, nope,");
  await page.getByRole("button", { name: "Open and assess case", exact: true }).click();
  await expect(page.getByRole("alert")).toHaveText("Enter numeric temperatures.");
  await readings.fill("، -20, -19, -18, ");
  await page.getByLabel("Days since production").fill("1");
  const result = page.waitForResponse((r) => r.url().endsWith("/cases") && r.request().method() === "POST");
  await page.getByRole("button", { name: "Open and assess case", exact: true }).click();
  const response = await result;
  expect(response.request().postDataJSON().readings_c).toEqual([-20, -19, -18]);
  expect(response.status()).toBe(201);
  expect((await response.json()).assessment.disposition).toBe("accept");
});

test("evidence review uses the same parser and retains named-user approval gates", async ({ page }) => {
  await page.goto("/cases");
  await page.getByRole("button", { name: "Open and assess case", exact: true }).click();
  await expect(page.getByRole("button", { name: "Confirm and continue", exact: true })).toBeVisible();
  await page.getByLabel("Temperatures, separated by commas").fill("3.2, 0, 3.5,");
  const result = page.waitForResponse((r) => /\/cases\/[^/]+\/answer$/.test(r.url()));
  await page.getByRole("button", { name: "Confirm and continue", exact: true }).click();
  const response = await result;
  expect(response.request().postDataJSON().evidence.readings_c).toEqual([3.2, 0, 3.5]);
  expect(response.status()).toBe(403);
  await expect(page.getByRole("alert")).toContainText("named case owner");
});

test("keyboard focus uses the dark brand outline", async ({ page }) => {
  await page.goto("/cases");
  const button = page.getByRole("button", { name: "Open and assess case", exact: true });
  await button.focus();
  const style = await button.evaluate((element) => {
    const css = getComputedStyle(element);
    return { color: css.outlineColor, width: css.outlineWidth, style: css.outlineStyle };
  });
  expect(style.color).toBe("rgb(23, 100, 81)");
  expect(parseFloat(style.width)).toBeGreaterThanOrEqual(2);
  expect(style.style).toBe("solid");
});

test("a missing page module offers recovery instead of a blank screen", async ({ page }) => {
  await page.route("**/src/pages/CasesPage.tsx*", (route) => route.fulfill({ status: 404, body: "Not found" }));
  await page.goto("/");
  await page.getByRole("link", { name: "Cases", exact: true }).click();
  await expect(page.getByRole("heading", { name: "This page could not load" })).toBeVisible();
  await page.unroute("**/src/pages/CasesPage.tsx*");
  await page.getByRole("button", { name: "Reload page", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Shipment case review" })).toBeVisible();
});

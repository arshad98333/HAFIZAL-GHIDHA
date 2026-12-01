import { test, expect, type Page } from "@playwright/test";

const token = "eval-reader-token-local-only-0000000000";

async function authenticate(page: Page) {
  await page.getByLabel("Access token").fill(token);
  await page.getByRole("button", { name: "Use token", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: "Token set" })).toBeVisible();
}

test("all routes load and Arabic direction persists after refresh", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  for (const route of ["/", "/simulation", "/ask", "/liveops"]) {
    await page.goto(route);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  }
  await page.getByRole("button", { name: "عربي", exact: true }).click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("lang", "ar");
  expect(errors).toEqual([]);
});

test("simulation inputs travel through the real API and render a trace", async ({ page }) => {
  await page.goto("/ask");
  await authenticate(page);
  await page.getByRole("link", { name: "Simulation", exact: true }).click();
  await expect(page.getByLabel("Access token")).toHaveCount(0);
  await expect(page.getByText("R010_expired", { exact: false }).first()).toBeVisible();
  const selects = page.locator("main select");
  await selects.nth(0).selectOption("frozen_goods");
  await selects.nth(1).selectOption("compressor_fail");
  await selects.nth(2).selectOption("OM");
  await selects.nth(3).selectOption("voice_note");
  const responsePromise = page.waitForResponse((r) => r.url().endsWith("/simulate") && r.request().method() === "POST");
  await page.locator("main button[type=submit]").click();
  const response = await responsePromise;
  const data = await response.json();
  expect(response.status()).toBe(200);
  expect(response.request().headers()["authorization"]).toBeUndefined();
  expect(data.product).toBe("frozen_goods");
  expect(data.jurisdiction).toBe("OM");
  expect(data.disposition).toBe("reject");
  await expect(page.getByText(data.rule_id, { exact: false }).first()).toBeVisible();
  await expect(page.getByText("Preview the evidence", { exact: true })).toBeVisible();
});

test("Ask requires credentials and supports a streamed answer and PDF download", async ({ page }) => {
  await page.goto("/ask");
  await page.locator("main textarea").fill("Fish commercial pressure");
  await page.locator("main button[type=submit]").click();
  await expect(page.getByText("Authentication required.", { exact: true })).toBeVisible();
  await authenticate(page);
  await page.locator("main textarea").fill("Fish commercial pressure");
  await page.locator("main button[type=submit]").click();
  await expect(page.getByText("Citation identifiers matched; claims are not verified", { exact: false })).toBeVisible();
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: /PDF/i }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toMatch(/\.pdf$/);
  expect(await download.failure()).toBeNull();
  await page.reload();
  await expect(page.getByRole("status").filter({ hasText: "Required for Ask" })).toBeVisible();
});

test("provider errors and unknown citations are visible", async ({ page }) => {
  await page.goto("/ask");
  await authenticate(page);
  await page.locator("main textarea").fill("provider failure");
  await page.locator("main button[type=submit]").click();
  await expect(page.getByText("Scripted provider unavailable", { exact: false }).first()).toBeVisible();
  await page.locator("main textarea").fill("invented citation");
  await page.locator("main button[type=submit]").click();
  await expect(page.getByText("The answer has missing or unknown citation identifiers.", { exact: false })).toBeVisible();
});

test("LiveOps generates a real synthetic scenario and streams an explanation", async ({ page }) => {
  await page.goto("/liveops");
  await authenticate(page);
  await page.getByRole("button", { name: "New scenario", exact: true }).click();
  await page.getByRole("button", { name: "Explain this scenario", exact: true }).click();
  await expect(page.getByText("Advisory: GCC-EDGE-015 requires QA review", { exact: false }).first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Explain this scenario", exact: true })).toBeEnabled();
});

test("simulation API failure is shown and retry recovers", async ({ page }) => {
  await page.route("**/api/simulate", (route) => route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "Evaluation service unavailable" }) }));
  await page.goto("/simulation");
  await expect(page.getByText("Evaluation service unavailable", { exact: true })).toBeVisible();
  await page.unroute("**/api/simulate");
  await page.locator("main button[type=submit]").click();
  await expect(page.getByText("Preview the evidence", { exact: true })).toBeVisible();
});

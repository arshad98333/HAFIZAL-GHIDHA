import { test, expect } from "@playwright/test";

const config = { mode: "auth0", domain: "tenant.example.auth0.com", client_id: "public-spa-id", audience: "https://coldchain.example/api" };

test("portfolio explains architecture, tradeoffs and measured limitations", async ({ page }, testInfo) => {
  await page.goto("/architecture");
  await expect(page.getByRole("heading", { name: "1. Follow the work" })).toBeVisible();
  const advice = page.getByRole("button", { name: "Ask for advice", exact: true });
  await advice.focus();
  await page.keyboard.press("Enter");
  await expect(advice).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("#journey-explanation")).toContainText("Enter a question");
  await expect(page.getByText("153 / 250", { exact: true })).toBeVisible();
  await expect(page.getByText("11 / 50", { exact: true })).toBeVisible();
  await expect(page.getByText(/Expert review is pending/)).toBeVisible();
  await expect(page.getByText(/Proposed pilot targets, not achieved outcomes/)).toBeVisible();
  await page.getByRole("button", { name: "Finding evidence", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Supply all country rules" })).toBeVisible();
  await expect(page.getByText("Longer context uses more tokens and still needs claim verification.")).toBeVisible();
  for (const width of [320, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.screenshot({ path: testInfo.outputPath(`architecture-${width}.png`), fullPage: true });
  }
});

test("walkthrough pauses, resets between paths and stops at the human decision", async ({ page }) => {
  await page.clock.install();
  await page.goto("/architecture");
  const detail = page.locator("#journey-explanation");
  await page.getByRole("button", { name: "Play walkthrough", exact: true }).click();
  await page.clock.runFor(2500);
  await expect(detail).toContainText("Step 2 of 6");
  await page.getByRole("button", { name: "Pause", exact: true }).click();
  await page.clock.runFor(10000);
  await expect(detail).toContainText("Step 2 of 6");
  await page.getByRole("button", { name: "Ask for advice", exact: true }).click();
  await expect(detail).toContainText("Step 1 of 6");
  await page.getByRole("button", { name: "Play walkthrough", exact: true }).click();
  await page.clock.runFor(12500);
  await expect(detail).toContainText("Step 6 of 6");
  await expect(page.getByRole("button", { name: "Next step", exact: true })).toBeDisabled();
  await page.clock.runFor(10000);
  await expect(detail).toContainText("Step 6 of 6");
  await page.getByRole("button", { name: "Replay", exact: true }).click();
  await expect(detail).toContainText("Step 1 of 6");
  await page.getByRole("button", { name: "Start again", exact: true }).click();
  await expect(page.getByRole("button", { name: "Play walkthrough", exact: true })).toBeVisible();
});

test("reduced motion keeps manual steps available and stops playback on preference change", async ({ page }) => {
  await page.clock.install();
  await page.goto("/architecture");
  await page.getByRole("button", { name: "Play walkthrough", exact: true }).click();
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(page.getByRole("button", { name: "Pause", exact: true })).toHaveCount(0);
  await page.clock.runFor(10000);
  await expect(page.locator("#journey-explanation")).toContainText("Step 1 of 6");
  await page.getByRole("button", { name: "Next step", exact: true }).click();
  await expect(page.locator("#journey-explanation")).toContainText("Step 2 of 6");
  await page.getByRole("button", { name: "Step 6 Decide what to do", exact: true }).click();
  await expect(page.locator("#journey-explanation")).toContainText("A qualified officer");
  await page.reload();
  await expect(page.getByRole("button", { name: "Play walkthrough", exact: true })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Next step", exact: true })).toBeEnabled();
});

test("Auth0 sign-in requests PKCE and the app API audience without exposing a secret", async ({ page }) => {
  await page.route("**/api/auth/config", route => route.fulfill({ json: config }));
  await page.route("https://tenant.example.auth0.com/**", route => route.fulfill({ contentType: "text/html", body: "Auth0 test boundary" }));
  await page.goto("/workspaces");
  await expect(page.getByLabel("Access token")).toHaveCount(0);
  await page.getByRole("button", { name: "Sign in", exact: true }).first().click();
  await page.waitForURL("https://tenant.example.auth0.com/authorize?**");
  const query = new URL(page.url()).searchParams;
  expect(query.get("client_id")).toBe(config.client_id);
  expect(query.get("audience")).toBe(config.audience);
  expect(query.get("response_type")).toBe("code");
  expect(query.get("code_challenge_method")).toBe("S256");
  expect(query.get("code_challenge")?.length).toBeGreaterThan(30);
  expect(query.has("client_secret")).toBe(false);
  expect(query.get("redirect_uri")).toBe("http://127.0.0.1:4173/auth/callback");
});

test("signed-out advisory access is gated while simulation remains public", async ({ page }) => {
  await page.route("**/api/auth/config", route => route.fulfill({ json: config }));
  await page.goto("/ask");
  await expect(page.getByRole("heading", { name: "Advisory access" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Sign in for advisory access", exact: true })).toBeEnabled();
  await expect(page.locator("main textarea")).toHaveCount(0);
  await page.getByRole("link", { name: "Try the public simulation" }).click();
  await expect(page.getByText("Preview the evidence", { exact: true })).toBeVisible();
});

test("configuration failure does not expose a legacy login fallback", async ({ page }) => {
  await page.route("**/api/auth/config", route => route.fulfill({ status: 503, json: { detail: "unavailable" } }));
  await page.goto("/workspaces");
  await expect(page.getByRole("alert")).toContainText("Authentication configuration is unavailable");
  await expect(page.getByLabel("Access token")).toHaveCount(0);
  for (const button of await page.getByRole("button", { name: "Sign in", exact: true }).all()) {
    await expect(button).toBeDisabled();
  }
});

test("demo access failure stays closed and retry restores access without a token field", async ({ page }) => {
  await page.route("**/api/auth/demo-session", route => route.fulfill({ status: 503, json: { detail: "Unavailable" } }));
  await page.goto("/ask");
  await expect(page.getByRole("alert")).toContainText("Demo access is temporarily unavailable");
  await expect(page.locator("main textarea")).toHaveCount(0);
  await expect(page.getByLabel("Access token")).toHaveCount(0);
  await page.unroute("**/api/auth/demo-session");
  await page.getByRole("button", { name: "Retry", exact: true }).click();
  await expect(page.getByRole("textbox", { name: "Your question", exact: true })).toBeVisible();
});

test("demo disabled requires configured access and has no manual secret field", async ({ page }) => {
  await page.route("**/api/auth/config", route => route.fulfill({ json: { mode: "legacy", public_demo: false } }));
  await page.goto("/ask");
  await expect(page.getByText("Demo access is not enabled on this deployment.")).toBeVisible();
  await expect(page.locator("main textarea")).toHaveCount(0);
  await expect(page.getByLabel("Access token")).toHaveCount(0);
});

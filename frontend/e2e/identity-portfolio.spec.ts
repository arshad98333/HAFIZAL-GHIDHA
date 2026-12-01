import { test, expect } from "@playwright/test";

const config = { mode: "auth0", domain: "tenant.example.auth0.com", client_id: "public-spa-id", audience: "https://coldchain.example/api" };

test("portfolio explains architecture, tradeoffs and measured limitations", async ({ page }, testInfo) => {
  await page.goto("/architecture");
  await expect(page.getByRole("heading", { name: "Request flow" })).toBeVisible();
  await expect(page.getByRole("img", { name: /People and agents authenticate/ })).toBeVisible();
  await page.getByText("Explore the three request paths", { exact: true }).click();
  await page.getByRole("button", { name: "Agent", exact: true }).click();
  await expect(page.getByRole("button", { name: "Agent", exact: true })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByText("3 / 24 grounded successes", { exact: false })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Design tradeoffs" })).toBeVisible();
  await page.locator("summary").filter({ hasText: "Python rules" }).click();
  await expect(page.getByText("Repeatable outcomes and testable rule precedence.", { exact: false })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: testInfo.outputPath("architecture.png"), fullPage: true });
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
  await expect(page.getByText("Field artifact preview", { exact: true })).toBeVisible();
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

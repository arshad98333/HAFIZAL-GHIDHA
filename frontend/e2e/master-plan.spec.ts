import { test, expect } from "@playwright/test";

for (const language of ["en", "ar"] as const) {
  test(`${language}: professional fonts, readable chart and compact assessment`, async ({ page }) => {
    await page.goto("/simulation");
    if (language === "ar") await page.getByRole("button", { name: "عربي", exact: true }).click();
    await expect(page.getByTestId("assessment-summary")).toBeVisible();
    const summary = await page.getByTestId("assessment-summary").boundingBox();
    expect(summary!.y).toBeLessThan(850);
    await expect(page.locator("figcaption")).toContainText(language === "ar" ? "قراءة" : "readings");
    await expect(page.locator("html")).toHaveAttribute("lang", language);
    await page.evaluate(() => document.fonts.ready);
    const font = await page.locator("body").evaluate((body) => getComputedStyle(body).fontFamily);
    expect(font).toContain(language === "ar" ? "Noto Sans Arabic Variable" : "Source Sans 3 Variable");
    for (const width of [320, 768, 1024, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    }
  });

  test(`${language}: Ask has a visible accessible question label`, async ({ page }) => {
    await page.goto("/ask");
    if (language === "ar") await page.getByRole("button", { name: "عربي", exact: true }).click();
    await expect(page.getByRole("textbox", { name: language === "ar" ? "سؤالك" : "Your question", exact: true })).toBeVisible();
  });

  test(`${language}: a case is saved with a mandatory human checkpoint`, async ({ page }) => {
    await page.goto("/cases");
    await page.getByLabel("Access token").fill("eval-reader-token-local-only-0000000000");
    await page.getByRole("button", { name: "Use token", exact: true }).click();
    if (language === "ar") await page.getByRole("button", { name: "عربي", exact: true }).click();
    await page.getByLabel(language === "ar" ? "درجات الحرارة، مفصولة بفواصل" : "Temperatures, separated by commas").fill(language === "ar" ? "3، 3.5، 4" : "3, 3.5, 4");
    await page.getByLabel(language === "ar" ? "أيام منذ الإنتاج" : "Days since production").fill("1");
    await page.getByRole("button", { name: language === "ar" ? "فتح الحالة وتقييمها" : "Open and assess case", exact: true }).click();
    await expect(page.getByRole("heading", { name: language === "ar" ? "جاهزة للمراجعة البشرية" : "Ready for human review", exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: language === "ar" ? "تسجيل الموافقة" : "Record approval", exact: true })).toHaveCount(0);
    await page.getByRole("button", { name: language === "ar" ? "حالاتي المحفوظة" : "My saved cases" }).click();
    await expect(page.getByRole("heading", { name: language === "ar" ? "الحالات المحفوظة" : "Saved cases", exact: true })).toBeVisible();
  });
}

import { chromium } from "@playwright/test";
const browser = await chromium.launch({
  channel: process.env.PLAYWRIGHT_CHANNEL || "msedge",
  headless: true,
});
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 960 },
  });
  page.on("pageerror", (e) => console.error(e.message));
  await page.goto("http://127.0.0.1:3000");
  await page
    .getByRole("heading", { name: "Dashboard" })
    .waitFor({ timeout: 15000 });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: "../data/dashboard.png" });
  await page
    .getByRole("button", { name: "Job Discovery", exact: true })
    .click();
  await page.locator("tbody button.jobName").first().click();
  await page.getByRole("dialog").waitFor();
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Dashboard", exact: true }).click();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(500);
  await page.screenshot({ path: "../data/mobile.png" });
  console.log(
    "Live discovery UI OK, mobile width",
    await page.locator("body").evaluate((el) => el.scrollWidth),
  );
} finally {
  await browser.close();
}

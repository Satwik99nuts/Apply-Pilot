import { expect, test } from "@playwright/test";

test("isolated profile through reviewed local form, tracking and report", async ({
  page,
}) => {
  const external: string[] = [];
  await page.route("**/*", (route) => {
    const url = new URL(route.request().url());
    if (url.hostname !== "127.0.0.1") {
      external.push(url.host);
      return route.abort();
    }
    return route.continue();
  });
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const heading = (name: string) =>
    page.getByRole("heading", { name, exact: true }).first();
  await page.goto("/");
  await expect(heading("Dashboard")).toBeVisible();
  await button("Candidate Profile").click();
  await page.locator('input[name="name"]').fill("Fixture Candidate");
  await page.locator('input[name="email"]').fill("fixture@example.invalid");
  await page.locator('input[name="years"]').fill("0");
  await page.locator('textarea[name="skills"]').fill("Python\nSQL");
  await page.locator('textarea[name="projects"]').fill("Python data analysis");
  await page.locator('[name="verified"]').check();
  await button("Save profile").click();
  await expect(page.getByText("Profile saved")).toBeVisible();
  await button("Job Discovery").click();
  await button("Import job").click();
  const dialog = page.getByRole("dialog");
  await dialog.locator('[name="title"]').fill("Python Developer");
  await dialog.locator('[name="company"]').fill("Local Fixture");
  await dialog.locator('[name="location"]').fill("India");
  await dialog
    .locator('[name="description"]')
    .fill("Python SQL developer, fresher");
  await dialog.getByRole("button", { name: "Import job" }).click();
  await page.locator(".jobName").first().click();
  await button("Prepare materials").click();
  await button("Autofill preview").click();
  await expect(page.locator('input[name="email"]')).toHaveValue(
    "fixture@example.invalid",
  );
  await button("Validate dry run").click();
  await expect(page.getByText("Dry run complete. Nothing sent.")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.locator('select[name="status"]').selectOption("Needs Review");
  await page.locator('[name="notes"]').fill("Test only");
  await button("Save tracking").click();
  await expect(page.getByText("Tracking updated")).toBeVisible();
  await page.keyboard.press("Escape");
  await button("Applications").click();
  await button("Kanban").click();
  await expect(page.locator(".kanban")).toContainText("Local Fixture");
  await button("Automation Settings").click();
  await button("Run now").last().click();
  await expect(page.getByText(/Report saved/).first()).toBeVisible();
  await button("Notifications").click();
  await expect(dialog).toContainText("Applications submitted · 0");
  await page.keyboard.press("Escape");
  for (const name of [
    "Analytics",
    "Recommended Jobs",
    "Saved Jobs",
    "Resume Manager",
    "Cover Letters",
    "Application Queue",
    "Interview Calendar",
    "Integrations",
    "Activity Logs",
  ]) {
    await button(name).click();
    await expect(heading(name)).toBeVisible();
  }
  await page.keyboard.press("Control+k");
  await expect(dialog).toBeVisible();
  await page.keyboard.press("Escape");
  await button("Switch theme").click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  expect(external).toEqual([]);
});

import { expect, test } from "@playwright/test";
import type { State } from "../components/core";

test("dashboard drill-downs, imports, tracker, calendar, settings and notification controls", async ({
  page,
  request,
}) => {
  const state = async (): Promise<State> =>
    (await request.get("/api/state")).json();
  const start = await state();
  expect(
    start.config.dry &&
      start.config.gmail === false &&
      start.config.notifications === false,
  ).toBeTruthy();
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("response", (r) => {
    if (r.status() >= 400 && r.url().includes("/api/"))
      errors.push(r.status() + " " + new URL(r.url()).pathname);
  });
  await page.route("**/*", (r) =>
    new URL(r.request().url()).hostname === "127.0.0.1"
      ? r.continue()
      : r.abort(),
  );
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const click = async (name: string) => button(name).click({ timeout: 9000 });
  const dialog = page.getByRole("dialog");
  const close = async () => page.keyboard.press("Escape");
  const api = async (name: string, url: string) => {
    const done = page.waitForResponse(
      (r) => r.url().endsWith("/api/" + url) && r.request().method() !== "GET",
    );
    await click(name);
    expect((await done).ok()).toBeTruthy();
  };
  await page.goto("/");
  await click("Toggle sidebar");
  await click("Toggle sidebar");
  await click("Import job");
  await click("CSV file");
  const csv =
    "title,company,location,description,posted\n" +
    Array.from(
      { length: 17 },
      (_, i) =>
        "QA Python Developer " +
        i +
        ",Fixture QA,India,Python fresher," +
        start.today,
    ).join("\n");
  await dialog
    .locator('[name="file"]')
    .setInputFiles({
      name: "test.csv",
      mimeType: "text/csv",
      buffer: Buffer.from(csv),
    });
  await api("Import CSV", "csv");
  await expect(dialog).toHaveCount(0);
  await expect(page.locator(".metric b").first()).toHaveText(
    String(start.jobs.length + 17),
  );
  await page.getByLabel("Activity range").selectOption("30");
  await page.locator(".metric").first().click();
  await expect(page.locator(".jobName")).toHaveCount(15);
  await click("Next");
  await expect(page.locator(".jobName")).toHaveCount(start.jobs.length + 2);
  await click("Previous");
  await click("Clear filter");
  await page.getByLabel("Sort", { exact: true }).selectOption("Company");
  const search = page.getByPlaceholder(/Search roles/);
  await search.fill("QA Python Developer 16");
  const item = (await state()).jobs.find((j) =>
    j.title.endsWith("Developer 16"),
  )!;
  await api("Save job", "jobs/" + item.id + "/save");
  await click("Saved Jobs");
  await expect(
    page.locator(".jobName").filter({ hasText: item.title }),
  ).toBeVisible();
  await api("Unsave", "jobs/" + item.id + "/save");
  await expect(
    page.locator(".jobName").filter({ hasText: item.title }),
  ).toHaveCount(0);
  await click("Applications");
  await search.fill("QA Python Developer 16");
  await page.locator(".jobName").click();
  await dialog
    .locator("select[name=status]")
    .selectOption("Interview Scheduled");
  await dialog
    .locator("input[name=confirmation]")
    .fill("fixture-confirmation-only");
  await dialog.locator("input[name=interview]").fill(start.today + "T14:00");
  await dialog.locator("input[name=follow_up]").fill(start.today);
  await dialog.locator("input[name=interview_notes]").fill("Fixture Round A");
  await api("Save tracking", "applications/" + item.application.id);
  await expect(dialog.getByText(/fixture-confirmation-only/)).toBeVisible();
  await dialog
    .locator("summary")
    .filter({ hasText: "Application timeline" })
    .click();
  await expect(dialog.getByText(/Manually confirmed/)).toBeVisible();
  await close();
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Export tracker" }).click();
  expect((await download).suggestedFilename()).toBe("applications.csv");
  await click("Interview Calendar");
  await expect(page.getByText(/Fixture Round A/)).toBeVisible();
  await click("Next");
  await click("Previous");
  await click("Today");
  await click("Dashboard");
  await expect(page.locator(".metric b").nth(3)).toHaveText("1");
  await expect(page.locator(".outcomes")).toContainText("100%");
  await page.locator(".metric").nth(3).click();
  await expect(page.locator(".jobName")).toHaveCount(1);
  await click("Notifications");
  await dialog.getByText(/Follow up with Fixture QA/).click();
  await expect(dialog).toContainText(item.title);
  await close();
  await click("Cover Letters");
  await page.locator("[name=question]").fill("When can you join?");
  await page.locator("[name=answer]").fill("Candidate fixture response");
  await api("Save answer", "answers");
  await expect(page.getByText("Answer saved.", { exact: false })).toBeVisible();
  await click("Integrations");
  await page
    .locator("input[accept='.eml']")
    .setInputFiles({
      name: "notice.eml",
      mimeType: "message/rfc822",
      buffer: Buffer.from("Subject: Interview invitation\n\nFixture employer"),
    });
  await api("Classify email", "inbox");
  await click("Notifications");
  await expect(dialog).toContainText("Interview invitation");
  await dialog
    .getByRole("button", { name: "Dismiss", exact: true })
    .first()
    .click();
  await expect(dialog).not.toContainText("Interview invitation");
  await close();
  await page.locator("input[name=company]").fill("Offline Fixture");
  await page.locator("input[name=token]").fill("offlinefixture");
  await api("Add board", "boards");
  await click("Disable");
  await expect(button("Sync")).toBeDisabled();
  await click("Enable");
  await expect(button("Sync")).toBeEnabled();
  await click("Disable");
  await expect(button("Sync")).toBeDisabled();
  await click("Automation Settings");
  await api("Enable schedule", "preferences");
  await api("Pause all", "preferences");
  await page.getByLabel("Discover jobs", { exact: true }).fill("08:17");
  await api("Save settings", "preferences");
  expect((await state()).preferences.schedule.discover).toBe("08:17");
  await button("Run now").first().click();
  await expect(button("Retry")).toBeVisible();
  await click("Retry");
  await expect(button("Retry")).toHaveCount(2);
  await click("Analytics");
  await page.getByLabel("Source metric").selectOption("Interviewed");
  await expect(page.getByText("Source performance")).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await click("Menu");
  await click("Dashboard");
  expect(
    await page.locator("body").evaluate((n) => n.scrollWidth),
  ).toBeLessThanOrEqual(390);
  expect(errors).toEqual([]);
});

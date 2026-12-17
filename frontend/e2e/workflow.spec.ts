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
    .fill(
      "Python SQL developer, fresher. Send your resume to jobs@example.invalid.",
    );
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
  await expect(dialog.getByLabel("Published contact")).toHaveValue(
    "jobs@example.invalid",
  );
  await dialog.getByLabel("Attach tailored resume").check();
  const download = page.waitForEvent("download");
  await button("Download unsent .eml").click();
  await expect((await download).suggestedFilename()).toMatch(
    /^draft-\d+\.eml$/,
  );
  await page.locator('select[name="status"]').selectOption("Needs Review");
  await page.locator('[name="notes"]').fill("Test only");
  await dialog.locator('[name="follow_up"]').fill("2020-01-01");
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
  await expect(dialog).toContainText("jobs@example.invalid");
  await expect(dialog).toContainText("Overdue");
  await button("Snooze until tomorrow").click();
  await expect(dialog).not.toContainText("Overdue");
  await expect(dialog).toContainText("Applications submitted · 0");
  await page.keyboard.press("Escape");
  await button("Dashboard").click();
  await button("Review drafts").click();
  await button("Review draft").click();
  await expect(dialog.getByLabel("Email body")).toHaveValue(
    /Fixture Candidate/,
  );
  await page.keyboard.press("Escape");
  await button("Integrations").click();
  await page.locator('input[accept=".eml"]').setInputFiles({
    name: "alert.eml",
    mimeType: "message/rfc822",
    buffer: Buffer.from(
      "Subject: Job alert\n\nhttps://www.linkedin.com/jobs/view/123456789?trackingId=abc",
    ),
  });
  await button("Classify email").click();
  await expect(
    page.getByText("Suggestion added to notifications"),
  ).toBeVisible();
  await button("Notifications").click();
  await button("Review LinkedIn job").click();
  await expect(dialog.locator('[name="url"]')).toHaveValue(
    "https://www.linkedin.com/jobs/view/123456789",
  );
  await dialog.locator('[name="company"]').fill("Example");
  await dialog.locator('[name="title"]').fill("Test Role");
  await dialog.getByRole("button", { name: "Import job" }).click();
  await expect(dialog.getByText("Already tracked")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(button("Enable daily email")).toBeDisabled();
  await page.getByText("Connect my Gmail for reports").click();
  await expect(button("Sign in with Google")).toBeEnabled();
  await expect(page.getByLabel("Desktop OAuth client JSON")).toHaveAttribute(
    "required",
    "",
  );
  await button("View last report").click();
  await expect(dialog).toContainText("Hiring email drafts · 1");
  await page.keyboard.press("Escape");
  await button("Add Himalayas").click();
  await expect(page.getByText("India and worldwide · Himalayas")).toBeVisible();
  await button("Add HN Hiring").click();
  await expect(page.getByText("Who is hiring? · HN Hiring")).toBeVisible();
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

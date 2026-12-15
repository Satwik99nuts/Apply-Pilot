import { test, expect } from "@playwright/test";
import type { State } from "../components/core";
import fs from "node:fs";
import path from "node:path";

// Explicit opt-in. Run against a new throwaway database on loopback, without traces.
test("review a local resume against current public ATS postings", async ({
  page,
  request,
}) => {
  test.setTimeout(210000);
  const pdf = process.env.APPLYPILOT_REVIEW_RESUME;
  if (!pdf || !fs.existsSync(pdf)) throw Error("Provide a local review resume");
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.name));
  page.on("response", (r) => {
    if (r.status() >= 400 && r.url().includes("/api/"))
      errors.push(r.status() + " " + new URL(r.url()).pathname);
  });
  await page.route("**/*", (route) => {
    if (new URL(route.request().url()).hostname !== "127.0.0.1") {
      errors.push("External browser request");
      return route.abort();
    }
    return route.continue();
  });
  const state = async (): Promise<State> =>
    (await request.get("/api/state")).json();
  const btn = (name: string) => page.getByRole("button", { name, exact: true });
  const click = async (name: string) => btn(name).click({ timeout: 16000 });
  const action = async (name: string, url: string) => {
    const result = page.waitForResponse(
      (r) => r.url().endsWith("/api/" + url) && r.request().method() !== "GET",
      { timeout: 65000 },
    );
    await click(name);
    expect((await result).ok()).toBeTruthy();
  };
  const initial = await state();
  expect(
    initial.config.dry &&
      !initial.config.notifications &&
      !initial.config.gmail &&
      !initial.config.lever,
  ).toBeTruthy();
  expect(initial.jobs.length + initial.resumes.length).toEqual(0);
  expect(initial.engine).toEqual("MiniLM");
  await page.goto("/");
  await click("Integrations");
  const boards = [
    ["Ashby", "certa", "Certa"],
    ["Lever", "zeta", "Zeta"],
    ["Greenhouse", "groww", "Groww"],
    ["Ashby", "atlan", "Atlan"],
  ];
  for (const [kind, token, company] of boards) {
    await page.locator("select[name=kind]").selectOption(kind);
    await page.locator("input[name=company]").fill(company);
    await page.locator("input[name=token]").fill(token);
    await action("Add board", "boards");
    await expect(page.locator("input[name=token]")).toHaveValue("");
  }
  await click("Dashboard");
  const sync = async () => {
    const last = page.waitForResponse(
      (r) => r.url().endsWith("/api/boards/1/sync"),
      { timeout: 85000 },
    );
    await click("Sync jobs");
    await last;
    await expect(btn("Sync jobs")).toBeEnabled({ timeout: 25000 });
  };
  await sync();
  const fresh = await state();
  expect(
    fresh.boards.every((b) => b.checked && !b.health.includes("Error")),
  ).toBeTruthy();
  expect(fresh.jobs.length).toBeGreaterThan(0);
  expect(fresh.jobs.every((j) => j.match.score === null)).toBeTruthy();
  await sync();
  const twice = await state();
  expect(twice.jobs.length).toEqual(fresh.jobs.length);
  expect(new Set(twice.jobs.map((j) => j.application.id)).size).toBe(
    twice.jobs.length,
  );
  console.log(
    "Two live reads",
    twice.boards.map((b) => [b.company, b.health]),
  );
  const picker = page.waitForEvent("filechooser");
  await click("Upload resume");
  await (await picker).setFiles(pdf);
  await expect(
    page.getByRole("heading", { name: "Candidate Profile" }),
  ).toBeVisible({ timeout: 16000 });
  const profile = (await state()).profile;
  expect(
    !profile.verified &&
      !!profile.email &&
      !!profile.name &&
      !!profile.phone &&
      !!profile.education.length &&
      !!profile.projects.length,
  ).toBeTruthy();
  await page.locator('[name="verified"]').check();
  await action("Save profile", "profile");
  const scored = await state();
  expect(
    scored.jobs.every(
      (j) =>
        j.match.score !== null && j.match.score >= 0 && j.match.score <= 100,
    ),
  ).toBeTruthy();
  expect(
    scored.jobs.every(
      (j) =>
        Math.abs(
          Object.values(j.match.parts).reduce((a, b) => a + b, 0) -
            j.match.score!,
        ) <= 0.501,
    ),
  ).toBeTruthy();
  const eligible = scored.jobs
    .filter((j) => j.match.eligibility === "Eligible")
    .sort((a, b) => b.match.score! - a.match.score!);
  console.log(
    "Compatibility",
    JSON.stringify({
      total: scored.jobs.length,
      eligible: eligible.length,
      review: scored.jobs.filter((j) => j.match.eligibility === "Review")
        .length,
      ineligible: scored.jobs.filter(
        (j) => j.match.eligibility === "Ineligible",
      ).length,
    }),
  );
  expect(eligible.length).toBeGreaterThan(0);
  const role = eligible.find((j) => /intern/i.test(j.title)) || eligible[0];
  console.log(
    "Public listing selected",
    role.title,
    role.company,
    role.match.score,
    role.match.parts,
  );
  await click("Dashboard");
  await expect(page.locator(".metric b").first()).toHaveText(
    String(scored.jobs.length),
  );
  await expect(page.locator(".metric b").nth(1)).toHaveText(
    String(eligible.length),
  );
  await expect(page.locator(".metric b").nth(2)).toHaveText(
    String(eligible.filter((j) => j.match.score! >= 80).length),
  );
  await click("Recommended Jobs");
  const listing = page
    .locator(".jobName")
    .filter({ hasText: role.title })
    .first();
  await listing.click();
  await expect(
    page.getByRole("link", { name: "Original listing", exact: true }).last(),
  ).toHaveAttribute("href", role.url);
  await action("Save job", "jobs/" + role.id + "/save");
  await action("Prepare materials", "jobs/" + role.id + "/prepare");
  await click("Preview packet");
  await expect(page.getByText("Draft answers", { exact: true })).toBeVisible();
  await page.keyboard.press("Escape");
  await click("Autofill preview");
  for (const field of ["name", "email", "phone"] as const) {
    const value = await page.locator("input[name=" + field + "]").inputValue();
    expect(value === profile[field]).toBeTruthy();
  }
  await action(
    "Validate dry run",
    "applications/" + role.application.id + "/dry-run",
  );
  await page.keyboard.press("Escape");
  await page.keyboard.press("Escape");
  await click("Resume Manager");
  await btn("View & compare").first().click();
  await expect(page.getByLabel("Compare with")).toBeVisible();
  await page.keyboard.press("Escape");
  await click("Cover Letters");
  await click("View letter & answers");
  await expect(page.getByText("Draft answers", { exact: true })).toBeVisible();
  await page.keyboard.press("Escape");
  const prepared = await state();
  expect(prepared.resumes.length).toBe(2);
  const r = prepared.resumes[0],
    l = prepared.letters[0];
  for (const [route, kind] of [
    ["resumes/" + r.id, "resume"],
    ["letters/" + l.id, "cover-letter"],
  ]) {
    for (const ext of ["pdf", "docx"]) {
      const result = await request.get("/api/" + route + "/" + ext);
      expect(result.ok()).toBeTruthy();
      const bytes = await result.body();
      expect(bytes.length).toBeGreaterThan(700);
      const dir = process.env.APPLYPILOT_REVIEW_OUTPUT;
      if (dir && process.env.APPLYPILOT_REVIEW_EXPORT === "yes") {
        fs.writeFileSync(path.join(dir, kind + "." + ext), bytes,{flag:"wx"});
      }
    }
  }
  await click("Automation Settings");
  await btn("Run now").nth(4).click();
  await expect(
    page.getByText(/queued for manual review/).first(),
  ).toBeVisible();
  await btn("Run now").last().click();
  await expect(page.getByText(/Report saved/).first()).toBeVisible();
  const end = await state();
  expect(
    end.jobs.every(
      (j) =>
        !j.application.submitted &&
        !j.application.attempted &&
        !j.application.approval,
    ),
  ).toBeTruthy();
  expect(end.jobs.find((j) => j.id === role.id)!.application.status).toBe(
    "Needs Review",
  );
  expect(
    end.notifications.some((n) =>
      n.details.includes("Applications submitted · 0"),
    ),
  ).toBeTruthy();
  expect(errors).toEqual([]);
});

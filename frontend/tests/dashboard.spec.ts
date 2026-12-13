import AxeBuilder from "@axe-core/playwright";
import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";
import type { DashboardData } from "../src/lib/contracts";
const snapshot: DashboardData = JSON.parse(
  await readFile(new URL("../.data/dashboard.json", import.meta.url), "utf8"),
);
const latest = snapshot.weeks.find((w) => w.week === snapshot.latest_week)!;

test("Google Play metrics and historical comparison", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Overview", exact: true }),
  ).toBeVisible();
  await expect(page.locator(".stat").first()).toContainText(
    String(latest.analytics.google_play.metrics.theme_metrics.processed),
  );
  await expect(page.getByLabel("Review source")).toHaveCount(0);
  await expect(page.locator(".coverage-banner")).toHaveCount(0);
  await expect(page.locator(".stat").nth(1)).toContainText("Key themes");
  await expect(page.locator(".intro-detail")).not.toContainText(
    "authentic quotes",
  );
  await expect(page.locator(".page-footer")).toContainText(
    "A learning project by Priyank Agrawal",
  );
  await page.getByRole("button", { name: "Methodology", exact: true }).click();
  const metrics = latest.analytics.google_play.metrics.theme_metrics;
  await expect(
    page.getByText("Specific theme coverage", { exact: true }),
  ).toBeVisible();
  await expect(page.locator(".content")).toContainText(
    `${metrics.outcomes.classified} / ${metrics.eligible} reviews (${(metrics.topic_coverage * 100).toFixed(1)}%)`,
  );
  await expect(page.locator(".content")).toContainText(
    "Independent semantic quality acceptance is pending.",
  );
  await page.getByRole("button", { name: "Trends", exact: true }).click();
  await expect(
    page.getByText("Compared with the previous week", { exact: true }),
  ).toBeVisible();
  const change = latest.analytics.google_play.comparison.theme_changes![0];
  await expect(page.getByRole("table").first()).toContainText(
    `${change.current_count} / ${change.current_denominator}`,
  );
  await expect(page.getByRole("table").first()).toContainText(
    `${change.previous_count} / ${change.previous_denominator}`,
  );
  await page.getByLabel("Reporting week").selectOption("2026-W48");
  await expect(
    page.getByText("No saved preceding-week analysis is available.", {
      exact: false,
    }),
  ).toBeVisible();
});

test("theme sentiment counts and review filters stay within the selected theme", async ({
  page,
}) => {
  await page.goto("/");
  const theme = latest.analytics.google_play.metrics.theme_metrics.themes[0];
  const distribution =
    latest.analytics.google_play.metrics.sentiment_by_theme[theme.theme_id];
  const chip = page.getByRole("button", {
    name: `${theme.name}: negative reviews (${distribution.counts.negative})`,
    exact: true,
  });
  await chip.click();
  const dialog = page.getByRole("dialog");
  await expect(page.getByLabel("Review sentiment")).toHaveValue("negative");
  await expect(dialog.locator(".evidence-list article")).toHaveCount(
    distribution.counts.negative,
  );
  const expected = latest.evidence.filter(
    (e) =>
      e.store === "google_play" &&
      e.theme === theme.theme_id &&
      e.sentiment === "negative",
  );
  for (const record of expected) await expect(dialog).toContainText(record.id);
  await page.getByLabel("Review sentiment").selectOption("neutral");
  await expect(dialog.locator(".evidence-list article")).toHaveCount(
    distribution.counts.neutral,
  );
  await page.getByLabel("Review sentiment").selectOption("all");
  await expect(
    dialog.getByText(
      new RegExp(`of ${distribution.denominator} matching reviews`),
    ),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Trends", exact: true }).click();
  await page
    .getByRole("button", {
      name: `${theme.name}: positive reviews (${distribution.counts.positive})`,
      exact: true,
    })
    .click();
  await expect(page.getByLabel("Review sentiment")).toHaveValue("positive");
  await expect(dialog.locator(".evidence-list article")).toHaveCount(
    distribution.counts.positive,
  );
});

test("exact searchable evidence, keyboard dismissal and canonical download", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: /^Weekly pulse/ }).click();
  const quote = latest.pulse.quotes[0];
  const quoteButton = page.getByRole("button", {
    name: `Inspect pulse quote 1: ${quote.quote}`,
  });
  await quoteButton.click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText(`${quote.store}:${quote.review_ref}`);
  await expect(dialog.locator(".evidence-text")).toContainText(quote.quote);
  await page
    .getByLabel("Search within these reviews")
    .fill("impossible-no-match-29383");
  await expect(dialog.getByText("No matching source reviews.")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).not.toBeVisible();
  await expect(quoteButton).toBeFocused();
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download Markdown" }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe(`groww-pulse-${latest.week}.md`);
  expect(await readFile((await download.path())!, "utf8")).toBe(
    latest.markdown,
  );
});

test("public reports expose sharing without administration", async ({
  page,
}) => {
  await page.goto(`/reports/${latest.week}`);
  await expect(
    page.getByRole("heading", { name: "Weekly pulse", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Settings", exact: true }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "Run history", exact: true }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("link", { name: "Owner sign-in" }),
  ).toHaveAttribute("href", "/admin");
  await expect(
    page.getByRole("button", { name: "Email this report", exact: true }),
  ).toBeDisabled();
  await expect(page.locator(".report-email")).toContainText(
    "shared by all visitors",
  );
});

test("visitor email request sends only the displayed version and shows confirmed status", async ({
  page,
}) => {
  let submitted: Record<string, string> | undefined;
  const receipt = "a".repeat(43);
  await page.route("**/api/report-email", async (route) => {
    if (route.request().method() === "GET")
      return route.fulfill({
        json: { enabled: true, remaining: submitted ? 2 : 3 },
      });
    submitted = route.request().postDataJSON();
    return route.fulfill({ status: 202, json: { receipt, state: "QUEUED" } });
  });
  await page.route(`**/api/report-email/${receipt}`, (route) =>
    route.fulfill({ json: { receipt, state: "SENT" } }),
  );
  await page.goto(`/reports/${latest.week}`);
  await page.getByLabel("Your email address").fill("visitor@example.com");
  await page
    .getByRole("button", { name: "Email this report", exact: true })
    .click();
  await expect(page.locator(".report-email [role=status]")).toContainText(
    "has been sent",
  );
  await expect(page.locator(".report-email")).toContainText(
    "2 slots available today.",
  );
  expect(submitted?.week).toBe(latest.week);
  expect(submitted?.report_version).toMatch(/^[a-f0-9]{64}$/);
  expect(Object.keys(submitted!)).toEqual([
    "recipient",
    "week",
    "report_version",
    "request_id",
  ]);
});

test("all views fit viewport and expose actual checkpoint state", async ({
  page,
}, testInfo) => {
  await page.goto("/");
  for (const name of [
    "Overview",
    "Weekly pulse",
    "Trends",
    "Product insights",
    "Methodology",
  ]) {
    await page
      .getByRole("button", { name: new RegExp(`^${name}`) })
      .first()
      .click();
    await expect(
      page.getByRole("heading", { name, exact: true, level: 1 }),
    ).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true);
    await page.evaluate(async () => {
      await Promise.all(document.getAnimations().map((a) => a.finished));
    });
    const accessibility = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(
      accessibility.violations.map((v) => ({
        id: v.id,
        nodes: v.nodes.map((n) => ({
          target: n.target,
          reason: n.failureSummary,
        })),
      })),
    ).toEqual([]);
  }
  await page.getByRole("button", { name: "Overview", exact: true }).click();
  await page.evaluate(async () => {
    await Promise.all(document.getAnimations().map((a) => a.finished));
  });
  await page.screenshot({
    path: `test-results/${testInfo.project.name}-overview.png`,
    fullPage: true,
  });
});

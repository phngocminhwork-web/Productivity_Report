import { expect, test } from "@playwright/test";

const LEGACY_URL = "http://127.0.0.1:8765/";

test.describe("Productivity Report Golden-Master & E2E", () => {
  test("matches legacy calculated values for EM_06 and AM_03 with zero console/network errors", async ({
    page,
    browser,
  }) => {
    const consoleErrors: string[] = [];
    const failedRequests: string[] = [];

    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("requestfailed", (req) => {
      failedRequests.push(`${req.method()} ${req.url()}`);
    });
    page.on("response", (res) => {
      if (res.status() >= 400 && !res.url().includes("bao_cao_ca.csv")) {
        failedRequests.push(`${res.status()} ${res.url()}`);
      }
    });

    const legacyPage = await browser.newPage();
    await legacyPage.goto(LEGACY_URL, { waitUntil: "networkidle" });
    await legacyPage.waitForSelector("#ringValue:not(:has-text('—'))");

    await page.goto("/", { waitUntil: "networkidle" });
    await page.waitForSelector("#ringValue:not(:has-text('—'))");

    for (const key of ["ringValue", "sidePieces", "sideStops", "sideIdle", "sideModel"]) {
      const legacyVal = (await legacyPage.locator(`#${key}`).textContent())?.trim();
      const nextVal = (await page.locator(`#${key}`).textContent())?.trim();
      expect(nextVal, `Mismatch for #${key} on EM_06`).toBe(legacyVal);
    }

    // Switch both to AM_03
    await legacyPage.selectOption("#machineSelect", "AM_03");
    await legacyPage.waitForSelector("#reportHeading:has-text('Auto Marking 03')");

    await page.selectOption("#machineSelect", "AM_03");
    await page.waitForSelector("#reportHeading:has-text('Auto Marking 03')");

    for (const key of ["ringValue", "sidePieces", "sideStops", "sideIdle", "sideModel"]) {
      const legacyVal = (await legacyPage.locator(`#${key}`).textContent())?.trim();
      const nextVal = (await page.locator(`#${key}`).textContent())?.trim();
      expect(nextVal, `Mismatch for #${key} on AM_03`).toBe(legacyVal);
    }

    await legacyPage.close();
    expect(consoleErrors).toEqual([]);
    expect(failedRequests).toEqual([]);
  });

  test("supports reporting windows, day sync between Daily & Downtime, and zero overflow", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/", { waitUntil: "networkidle" });
    await page.waitForSelector("#ringValue:not(:has-text('—'))");

    // Check window switch to two_shifts and admin
    await page.selectOption("#windowSelect", "two_shifts");
    await expect(page.locator("#overviewShiftPanel")).toContainText("Sản lượng theo 2 ca");

    await page.selectOption("#windowSelect", "admin");
    await expect(page.locator("#overviewShiftPanel")).toHaveCount(0);

    await page.selectOption("#windowSelect", "full");
    await expect(page.locator("#overviewShiftPanel")).toContainText("Sản lượng theo 3 ca");

    // Navigate to Ngày & giờ, pick a specific day, verify Dừng máy syncs
    await page.locator('button[data-view="daily"]').first().click();
    await page.waitForSelector("#hourDay");
    const dayOptions = await page.locator("#hourDay option").allTextContents();
    expect(dayOptions.length).toBeGreaterThan(1);
    const targetDay = dayOptions[1];
    await page.selectOption("#hourDay", targetDay);

    await page.locator('button[data-view="stop"]').first().click();
    await page.waitForSelector("#stopDay");
    await expect(page.locator("#stopDay")).toHaveValue(targetDay);

    // Desktop overflow check
    const desktopOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    expect(desktopOverflow).toBe(false);

    // Mobile overflow check
    await page.setViewportSize({ width: 390, height: 844 });
    const mobileOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    expect(mobileOverflow).toBe(false);
  });
});

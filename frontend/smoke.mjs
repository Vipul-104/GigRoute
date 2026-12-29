import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "chrome", headless: true });
try {
  const page = await browser.newPage({
    viewport: { width: 1366, height: 900 },
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const click = (name) =>
    page.getByRole("button", { name, exact: true }).click({ timeout: 12000 });
  const shot = async (name) => {
    await page.waitForTimeout(450);
    await page.screenshot({
      path: "test-results/" + name + ".jpg",
      quality: 78,
      fullPage: true,
    });
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      name + " overflow",
    );
  };
  await page.goto("http://127.0.0.1:8000/");
  await shot("home");
  await click("Trip map");
  await page.getByText("Sample pickup route").waitFor();
  await click("Workforce map");
  await click("Overview");
  await click("Sign in");
  await click("Close");
  await page.getByText("Explore partner demo").click();
  await page.getByText("Your top match").waitFor();
  await shot("partner");
  await click("Daily plan");
  const start = page.locator("select[name=start]");
  const end = page.locator("select[name=end]");
  assert.equal(await start.locator("option:checked").textContent(), "6:00 AM");
  assert.equal(await end.locator("option:checked").textContent(), "12:00 AM (end of day)");
  await end.selectOption("6");
  await click("Optimise my day");
  await page.getByText(/Choose an end time/).waitFor();
  await end.selectOption({ label: "10:00 PM" });
  await click("Optimise my day");
  await page.getByText("Projected net").waitFor();
  await shot("plan");
  await click("Exit demo");
  await page.getByText("Explore company demo").click();
  await page.getByText("Shift staffing").waitFor();
  await shot("company");
  await page.setViewportSize({ width: 390, height: 844 });
  await click("Demand forecast");
  await page.locator(".leaflet-container").waitFor();
  await shot("mobile-demand");
  await click("Exit demo");
  await shot("mobile");
  assert.deepEqual(errors, []);
  console.log("Desktop and mobile checks passed");
} finally {
  await browser.close();
}

import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const browser = await chromium.launch({channel:"chrome",headless:true});
try {
  const page=await browser.newPage({viewport:{width:390,height:844}});
  page.setDefaultTimeout(10000);
  const base="http://127.0.0.1:8000";
  await page.goto(base);
  await page.getByText("Explore company demo").click();
  await page.getByText("Shift staffing").waitFor();
  await page.locator(".panel input[type=date]").fill("2027-01-01");
  const stats=page.locator(".panel .stats strong");
  assert.equal(await stats.count(),2);
  assert.equal(await stats.last().textContent(),"12");
  console.log("Kothrud morning 1 Jan",await stats.allTextContents());
  await page.locator(".panel input[type=date]").fill("2027-01-02");
  assert.equal(await stats.last().textContent(),"0");
  assert.equal(await page.locator(".panel table,.panel .recharts-wrapper").count(),0);
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.getByRole("button",{name:"Supply map"}).click();
  await page.getByText("Staffing scenario").waitFor();
} finally {await browser.close()}

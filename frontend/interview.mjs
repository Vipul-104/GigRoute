import { chromium } from "playwright-core";
import { readFileSync, mkdirSync } from "node:fs";
const password = readFileSync(0, "utf8").trim();
const check = process.argv.includes("--check");
const browser = await chromium.launch({channel:"chrome", headless:check});
try {
  const pages = [];
  mkdirSync("test-results", {recursive:true});
  for (const role of ["company","admin","partner"]) {
    const context = await browser.newContext({viewport:check ? {width:1440,height:950} : null});
    const page = await context.newPage();
    page.setDefaultTimeout(30000);
    await page.goto("http://127.0.0.1:"+Number(process.argv[2]));
    const click = name => page.getByRole("button",{name,exact:true}).click();
    await click("Sign in");
    await page.locator("dialog input[name=email]").fill(role+"@example.test");
    await page.locator("dialog input[name=password]").fill(password);
    await page.locator("dialog form button").click();
    await click("Overview");
    if (role === "partner") {
      await click("Turn on availability");
      await page.getByRole("button",{name:"Go offline"}).waitFor();
    }
    const section = {admin:"Accounts",company:"Listings",partner:"Marketplace"}[role];
    await click(section);
    await page.getByText(role === "company" ? "Edit listing" : "Kothrud Fresh",{exact:false}).first().waitFor({timeout:6000}).catch(async err=>{
      if(role!=="partner") throw err;
      await page.locator("article").first().waitFor();
    });
    await click("Overview");
    await page.evaluate(r=>document.title="GigRoute | "+r,role);
    await page.screenshot({path:"test-results/interview-"+role+".png"});
    console.log(role+" ready");
    pages.push(page);
  }
  if (!check) await Promise.all(pages.map(p=>p.isClosed()?null:p.waitForEvent("close",{timeout:0})));
} finally {
  await browser.close();
}


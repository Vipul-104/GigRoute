import { chromium } from "playwright-core";
import assert from "node:assert/strict";

const browser = await chromium.launch({ channel: "chrome", headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  const base = "http://127.0.0.1:8000";
  const data = await (await page.request.get(base+"/api/workspace?demo=partner")).json();
  const shift = {...data.offers[0], application_id: 123, status:"Pending", started_at:null, earning_record_id:null};
  data.apps = [shift];
  data.demo = false;
  await page.route("**/api/workspace", route => route.fulfill({json:data}));
  await page.route("**/api/deliveries", route => route.fulfill({json:[
    [123,shift.status,shift.started_at,shift.earning_record_id]
  ]}));
  await page.route("**/api/action", route => {
    const body = route.request().postDataJSON();
    assert.equal(body.aid, 123);
    if (body.action==="start") shift.started_at = "2026-12-28 06:00";
    else if (body.action==="record") shift.earning_record_id="test";
    else throw Error("Unexpected action");
    return route.fulfill({json:{ok:true}});
  });
  await page.goto(base);
  await page.getByText("Your top match").waitFor();
  assert.equal(await page.getByText("Start delivery").count(),0);
  shift.status="Accepted";
  await page.getByText("Start delivery").waitFor({timeout:18000});
  await page.screenshot({path:"test-results/accepted.jpg",fullPage:true});
  await page.getByText("Start delivery").click();
  await page.getByText("Delivery in progress").waitFor();
  assert.match(await page.getByText("Pickup directions").getAttribute("href"),/destination=/);
  await page.getByText("Finish & report earnings").click();
  await page.getByLabel("I completed this simulated shift.").check();
  await page.getByText("Save report").click();
  await page.getByText("Delivery in progress").waitFor({state:"detached"});
  console.log("Approval, pickup and completion passed with simulated browser responses");
} finally {
  await browser.close();
}

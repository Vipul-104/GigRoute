import {chromium} from "playwright-core"
import assert from "node:assert/strict"
import {readFileSync} from "node:fs"
const password=readFileSync(0,"utf8").trim()
const browser=await chromium.launch({channel:"chrome",headless:true})
try{
 const page=await browser.newPage()
 const errors=[]
 page.on("pageerror",e=>errors.push(e.message))
 page.setDefaultTimeout(12000)
 const click=name=>page.getByRole("button",{name,exact:true}).click()
 const base="http://127.0.0.1:"+Number(process.argv[2])
 await page.goto(base)
 for(const role of ["partner","company","admin"]){
  await click("Sign in")
  await page.locator('dialog input[name=email]').fill(role+"@example.test")
  await page.locator('dialog input[name=password]').fill(password)
  await page.locator('dialog form button').click()
  await click("Overview")
  if(role==="partner"){
   await click("Profile")
   await page.locator("input[name=minimum]").fill("600")
   await click("Save profile")
   await page.getByRole("status").filter({hasText:"Changes saved."}).waitFor()
   await click("Overview")
   await click("Turn on availability")
   await click("Trip map")
   await page.locator(".leaflet-container").waitFor()
   await click("Marketplace")
   await page.locator("article").first().waitFor()
   await click("Daily plan")
   await click("Optimise my day")
   await page.getByText("Projected net").waitFor()
  }else if(role==="company"){
   await click("Profile")
   await click("Warehouses")
   await page.getByText("Edit Preview warehouse").click()
   await click("Listings")
   await page.getByText("Edit listing").first().click()
   await page.locator('article input[name=pay]').fill("42")
   await click("Save changes")
   await page.getByRole("status").filter({hasText:"Changes saved."}).waitFor()
   await click("Supply map")
   await click("Check nearby workforce")
   await page.getByText(/estimated from home area/).waitFor()
   await click("Demand forecast")
   await page.getByText("Reporting days / 28").waitFor()
  }else{
   await click("Registrations")
   await click("Accounts")
   await page.getByText("Simulated Shop").waitFor()
   await click("Demo companies")
   await click("Provision unowned demo accounts")
   await page.getByText("Save manager").first().waitFor()
   await click("Applications")
   await click("Listings")
  }
  await page.screenshot({path:"test-results/"+role+"-signed-in.jpg"})
  await click("Sign out")
  await page.getByText("Choose your workspace").waitFor()
  console.log(role+" passed")
 }
 assert.deepEqual(errors,[])
}finally{await browser.close()}

/* Run from the repository root with playwright-core and a local Chromium/Chrome. */
const {chromium} = require("playwright-core");
const assert = require("node:assert/strict");
const {pathToFileURL} = require("node:url");
const path = require("node:path");
const fs = require("node:fs");
const print = console.log;

async function checkControls(page) {
  for (const size of [25,35,50]) {
    await page.locator('[data-size="'+size+'"]').click();
    assert.equal(await page.locator("#launch-table tr").count(),8);
    assert.match(await page.locator("#launch-insight").innerText(),new RegExp(size+" vehicles","i"));
  }
  await page.locator('[data-tab="overview"]').click();
  await page.selectOption("#global-depot-select","AUS-01");
  await page.selectOption("#global-window-select","last_30d");
  const kpis = await page.locator("#exec-kpi-grid").innerText();
  const rate = await page.evaluate(() => window.FLEET_DASHBOARD_DATA.launch.gates[0].value);
  assert(kpis.includes(rate.toFixed(2)+"%") || kpis.includes(rate.toFixed(1)+"%"));
  await page.locator('[data-tab="depots"]').click();
  await page.locator('[data-sort="target_score"]').click();
  assert.equal(await page.locator("#depot-scorecard-tbody tr").count(),6);
  await page.locator('[data-tab="simulator"]').click();
  for (const preset of ["conservative","ambitious","base"]) {
    await page.locator('[data-preset="'+preset+'"]').click();
  }
  await page.locator('[data-scope="lagging"]').click();
  await page.locator('[data-tab="regulatory"]').click();
  await page.locator("#reg-cpuc-unit button").last().click();
}

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome", headless:true,
    args:["--disable-background-networking","--disable-sync","--no-first-run"]
  });
  try {
    const failures = [];
    for (const width of [1440, 768, 390, 320]) {
      const page = await browser.newPage({viewport:{width, height:940}, offline:true});
      page.setDefaultTimeout(6000);
      page.on("pageerror", e => failures.push(String(e)));
      page.on("requestfailed", r => failures.push("Missing " + r.url().split("/").pop()));
      page.on("console", m => { if(m.type() === "error") failures.push(m.text().slice(0,240)); });
      await page.goto(pathToFileURL(path.resolve("dashboard/index.html")).href);
      await page.waitForTimeout(350);
      if(process.env.CAPTURE && width === 1440) {
        fs.mkdirSync("reports/figures", {recursive:true});
        await page.screenshot({path:"reports/figures/dashboard.png",animations:"disabled"});
      }
      if(process.env.MOBILE && width === 390) await page.screenshot({path:process.env.MOBILE});
      const tabs = page.locator(".tab-btn");
      const count = await tabs.count();
      assert.equal(count, 7);
      for (let i=0; i<count; i++) {
        await tabs.nth(i).click();
        await page.waitForTimeout(130);
        const stats = await page.evaluate(() => {
          const panel = document.querySelector(".tab-panel.active");
          const plots = Array.from(panel.querySelectorAll(".js-plotly-plot"));
          return {panel:panel.id, plots:plots.length, empty:plots.filter(p=>!p.data?.length || !p.querySelector("svg") || p.offsetWidth===0).length,
            overflow:Math.max(document.documentElement.scrollWidth,document.body.scrollWidth)-window.innerWidth};
        });
        if (stats.plots < [1,2,4,2,4,2,2][i] || stats.empty || stats.overflow > 1) failures.push([width,stats]);
      }
      await tabs.first().focus();
      await page.keyboard.press("ArrowRight");
      assert.equal(await tabs.nth(1).getAttribute("aria-selected"),"true");
      await page.keyboard.press("Home");
      assert.equal(await tabs.first().getAttribute("aria-selected"),"true");
      await checkControls(page);
      print(width, "px", count, "views checked");
      await page.close();
    }
    assert.deepEqual(failures,[]);
  } finally {
    await browser.close();
  }
})().catch(e => {console.error(e); process.exitCode=1;});

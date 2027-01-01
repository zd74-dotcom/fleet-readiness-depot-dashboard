/* Run from the repository root with playwright-core and a local Chromium/Chrome. */
const {chromium} = require("playwright-core");
const assert = require("node:assert/strict");
const {pathToFileURL} = require("node:url");
const path = require("node:path");
const fs = require("node:fs");
const print = console.log;

async function checkResearch(page, width) {
  const report = JSON.parse(fs.readFileSync("research/results.json","utf8"));
  await page.locator('a[href="research.html"]').first().click();
  await page.waitForURL(/\/research\.html$/);
  assert.deepEqual(JSON.parse(await page.locator("#data").textContent()),report);
  assert.equal(await page.locator("#intro").textContent(),report.headline);
  assert.equal(await page.locator("#decision").textContent(),report.decision);
  assert((await page.locator("#snapshot").getAttribute("href")).endsWith(report.evidence.snapshot));
  async function verifyLayout() {
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth-window.innerWidth);
    assert(overflow<=1,"Research overflow at " +width+ "px");
    assert(!/NaN|Infinity|undefined|@@DATA@@/.test(await page.locator("body").innerText()));
  }
  await verifyLayout();
  if (process.env.STUDY_CAPTURE && [1440,390].includes(width)) {
    await page.screenshot({path:process.env.STUDY_CAPTURE+width+".png",fullPage:true});
  }
  const answer = page.locator("#answer");
  assert.equal(await page.locator(".bar").count(),5);
  for (const prefix of ["plan_",""]) {
    await page.selectOption("#volume",prefix);
    assert((await page.locator("#answer-label").textContent()).includes(prefix ? "Estimated trips" : "Actual trips"));
    for (const rule of ["month_lag","quarter"]) {
      await page.selectOption("#rule",rule);
      for (const buffer of [0,10,30,100]) {
        await page.fill("#buffer",String(buffer));
        const mult = 1 + buffer/100;
        const gap = report.months.slice(-3).reduce((s,r)=>s+r.actual-r[prefix+rule]*mult,0)/1e6;
        const label = Math.abs(gap)<.005 ? "Within 5k mi" :
          Math.abs(gap).toFixed(2)+"M "+(gap>0?"short":"over");
        assert.equal(await answer.innerText(),label);
        const misses=report.months.filter(m=>m[prefix+rule]*mult<m.actual).length;
        assert((await page.locator("#chartnote").innerText()).includes(misses+" of 15 months"));
        await verifyLayout();
      }
    }
    await page.fill("#buffer","101");
    assert(await page.locator("#error").isVisible());
    await page.fill("#buffer","0");
    const observed=await page.locator("#table tr").first().locator("td").allTextContents();
    const errors=prefix ? report.planned_wape : report.wape;
    assert.deepEqual(observed,["quarter","month_lag"].map(k=>errors.all[k].toFixed(2)+"%"));
  }
  await verifyLayout();
  await page.locator('nav a[href="index.html"]').click();
  await page.waitForURL(/\/index\.html$/);
}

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
      await checkResearch(page, width);
      print(width, "px", count, "views checked");
      await page.close();
    }
    assert.deepEqual(failures,[]);
  } finally {
    await browser.close();
  }
})().catch(e => {console.error(e); process.exitCode=1;});

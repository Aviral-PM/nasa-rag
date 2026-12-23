// Requires Playwright, local Chrome, and make serve. No public network requests.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({channel:"chrome",headless:true});
  try {
    for (const [width, height, colorScheme] of [[1280,840,"light"],[390,844,"dark"]]) {
      const page = await browser.newPage({viewport:{width,height},colorScheme});
      await page.route("**/*", r => r.request().url().startsWith("http://127.0.0.1:8765/") ? r.continue() : r.abort());
      const errors=[];
      page.on("pageerror",e=>errors.push(e.message));
      page.setDefaultTimeout(6000);
      const snap = async name => {
        await page.evaluate(()=>document.fonts.ready);
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
        await page.screenshot({path:"data/screens/"+colorScheme+"-"+name+".png",fullPage:!["reader","library"].includes(name)});
      };
      await page.goto("http://127.0.0.1:8765/");
      await page.waitForSelector("#submit:enabled");
      assert.equal(await page.locator("header").count(),1);
      await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))));
      await snap("home");
      await page.click("#examples button:first-of-type");
      await page.waitForSelector("#preview:visible");
      assert.match(await page.innerText("#quote"),/5.4 nmi/);
      assert.match(await page.getAttribute("#pdf","href"),/#page=10$/);
      await snap("answer");
      await page.click("#view");
      await page.waitForSelector("#page:visible");
      await snap("reader");
      assert(await page.evaluate(()=>document.querySelector("#reader").scrollWidth <= document.querySelector("#reader").clientWidth));
      await page.click("#zoom");
      assert.equal(await page.innerText("#zoom"),"Fit page");
      await page.click("#zoom");
      await page.click("#next");
      await page.waitForSelector("#page:visible");
      assert.match(await page.innerText("#number"),/Page 11/);
      await page.click("#prev");
      await page.waitForSelector("#page:visible");
      await page.keyboard.press("Escape");
      await page.click("#browse");
      assert.equal(await page.locator("#books button").count(),20);
      await page.fill("#filter","orion");
      assert.equal(await page.locator("#books button").count(),3);
      await snap("library");
      await page.click("#books button:first-child");
      await page.waitForSelector("#page:visible");
      assert(await page.isDisabled("#prev"));
      await page.click("#reader .close");
      await page.click("#library .close");
      await page.fill("#q","Who won the Kentucky Derby in 1922?");
      await page.press("#q","Enter");
      await page.getByText(/enough evidence/).waitFor();
      assert(await page.isHidden("#result"));
      await snap("refusal");
      await page.click("#theme");
      assert.notEqual(await page.getAttribute("html","data-theme"),colorScheme);
      assert.deepEqual(errors,[]);
      console.log(colorScheme, width, "passed");
      await page.close();
    }
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});

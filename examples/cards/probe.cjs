// 只检查 README 指定的入口在第一次断网打开时是否能进入应用。
const fs = require('node:fs');
const {pathToFileURL} = require('node:url');
const {createHash} = require('node:crypto');
const assert = require('node:assert/strict');
const {chromium, firefox, webkit} = require('playwright');
const file = process.argv[2];
if (!file) throw Error('请提供固定版本 FlashLearn 的 index.html');
const html = fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n');
assert.equal(createHash('sha256').update(html).digest('hex'),
  '238d8400ca84e68c83248d2f5c5e1c3cf3ee2c19f4c92fd97c29f81a4050b6a7',
  '待测文件不符合所列版本');
(async () => {
  for (const [name, engine, options] of [['chrome',chromium,{channel:'chrome'}],
      ['firefox',firefox,{}],['webkit',webkit,{}]]) {
    const browser = await engine.launch(options);
    try {
      const ctx = await browser.newContext({offline:true,serviceWorkers:'block'});
      const page = await ctx.newPage();
      const requested = [], errors = [];
      await ctx.route(/^https?:/, async route => {
        requested.push(new URL(route.request().url()).hostname);
        await route.abort('internetdisconnected');
      });
      page.on('pageerror', e => errors.push(e.message));
      await page.goto(pathToFileURL(file).href,{waitUntil:'load',timeout:12000});
      const root = page.locator('#root');
      await root.waitFor({state:'attached'});
      const details = {
        name, version:browser.version(), title:await page.title(),
        remoteScripts:await page.locator('script[src^="https"]').count(),
        requests:requested.sort(), mountedChildren:await root.locator(':scope > *').count(),
        visibleText:(await page.locator('body').innerText()).trim().length,
        buttons:await page.getByRole('button').count(), errors
      };
      console.log(JSON.stringify(details));
      assert.equal(details.remoteScripts,4);
      assert.equal(details.mountedChildren,0);
      assert.equal(details.visibleText,0);
      assert.equal(details.buttons,0);
    } finally {await browser.close()}
  }
})().catch(e=>{console.error(e);process.exitCode=1});

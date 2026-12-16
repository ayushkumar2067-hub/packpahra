// Run with Playwright installed. Pass a deployed URL or the path to a built worker.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const target=process.argv[2];
const remote=target.startsWith('https://');
(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try {
    const errors=[];
    const page=await browser.newPage({acceptDownloads:true});
    page.on('pageerror',e=>errors.push(e.message));
    if(!remote){
      const worker=(await import(require('node:path').resolve(target))).default;
      await page.route('https://demo.test/**',async route=>{
        const res=await worker.fetch(new Request(route.request().url()));
        await route.fulfill({status:res.status,headers:Object.fromEntries(res.headers),body:await res.text()});
      });
    }
    page.setDefaultTimeout(24000);
    for(const width of [1366,390,320]){
      await page.setViewportSize({width,height:width===320?640:800});
      await page.goto(remote?target:'https://demo.test/');
      await page.waitForSelector('#examples button');
      assert.equal(await page.locator('#examples button').count(),3);
      assert.equal(await page.locator('.package').count(),6);
      console.log('width, scroll, overflow',width,await page.evaluate(()=>[scrollY,document.documentElement.scrollWidth-innerWidth]));
      if(process.env.CAPTURE) await page.screenshot({path:'/private/tmp/pp-ui-'+width+'.png'});
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
      assert.equal(await page.evaluate(()=>scrollY),0);
      if(width===320)continue;
      await page.click('.stat.block');
      assert.equal(await page.locator('.package').count(),2);
      await page.fill('#search','minimist');
      assert.equal(await page.locator('.package').count(),1);
      for(const [action,spec] of [['allow','lodash@4.18.1'],['quarantine','urllib3==1.26.4'],['block','minimist@1.2.5']]){
        await page.click('#examples .'+action);
        await page.waitForSelector('#submit:enabled');
        const label=await page.innerText('#feedback');
        console.log(width,label.slice(0,135));
        assert.ok(label.startsWith('Live result · '+spec));
        assert.equal(await page.getAttribute('#feedback','data-action'),action);
        assert.equal(await page.locator('#detail .badge.'+action).count(),1);
        assert.equal(await page.inputValue('#spec'),spec);
        assert.match(await page.innerText('#detail'),/Unsigned/);
        assert.equal(await page.inputValue('#search'),'');
        assert.equal(await page.inputValue('#filter'),'');
      }
      assert.equal(await page.locator('.package').count(),9);
      await page.fill('#spec','bad');
      await page.click('#submit');
      assert.equal(await page.getAttribute('#spec','aria-invalid'),'true');
      await page.click('#refresh');
      assert.equal(await page.getAttribute('#spec','aria-invalid'),null);
      assert.equal(await page.locator('.package').count(),6);
    }
    await page.route('https://registry.npmjs.org/**',r=>r.abort());
    await page.click('#examples .allow');
    await page.waitForSelector('#submit:enabled');
    assert.match(await page.innerText('#feedback'),/saved example/);
    assert.match(await page.innerText('#detail'),/verified at capture/);
    await page.unroute('https://registry.npmjs.org/**');
    await page.route('https://api.osv.dev/**',r=>r.abort());
    await page.click('#examples .allow');
    await page.waitForSelector('#submit:enabled');
    assert.match(await page.innerText('#feedback'),/Quarantine.*could not complete/);
    await page.unroute('https://api.osv.dev/**');
    await page.fill('#spec','requests==2.32.3');
    await page.click('#submit');
    await page.waitForSelector('#submit:enabled');
    assert.match(await page.innerText('#feedback'),/Live result · requests/);
    const [dl]=await Promise.all([page.waitForEvent('download'),page.click('#export')]);
    const sbom=JSON.parse(fs.readFileSync(await dl.path()));
    assert.equal(sbom.components.length,7);
    assert.equal(sbom.bomFormat,'CycloneDX');
    assert.deepEqual(errors,[]);
    console.log('PASS shortcuts, detail, filters, search, reset, error handling, manual lookup and export');
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

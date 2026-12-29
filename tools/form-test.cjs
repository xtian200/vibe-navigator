// 只由 demo.py 在新建的临时项目运行。网址由本轮子进程从标准输入传入。
const fs=require('node:fs');
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const {url,key,shot,nonce}=JSON.parse(fs.readFileSync(0,'utf8'));
assert.ok(/^http:\/\/127\.0\.0\.1:\d+\/form\/[a-f0-9]+$/.test(url));
assert.ok(['cards','library'].includes(key));
assert.match(nonce,/^[a-f0-9]{12}$/);
(async()=>{
  const browser=await chromium.launch({channel:'chrome'});
  try{
    const page=await browser.newPage({locale:'zh-CN',viewport:{width:1240,height:875}});
    page.setDefaultTimeout(7000);
    const errors=[],other=[];
    page.on('pageerror',e=>errors.push(e.message));
    page.on('request',r=>{if(r.url()!==url)other.push(r.url())});
    await page.goto(url);
    assert.ok((await page.title()).includes('合成演练 '+nonce));
    const byName=name=>page.getByRole('button',{name,exact:true});
    await byName('确认剩余 5 项').waitFor();
    const sources=page.locator('#check details');
    assert.equal(await sources.count(),5);
    await sources.first().locator('summary').click();
    assert.ok((await sources.first().innerText()).includes('notes.md'));
    // 截图只保留题目和已知来源，不含测试轮次、回执或填写的答案。
    if (shot) await page.locator('#check').screenshot({path:shot,animations:'disabled'});
    await byName('确认剩余 5 项').click();
    const device=page.getByRole('textbox',{name:'主要希望在哪些设备或环境上使用？',exact:true});
    await device.fill(key==='cards'?'教室里的电脑浏览器':'本机隔离的内存样本');
    await byName('提交问卷').click();
    await page.getByText('问卷完成 · Agent 可读',{exact:true}).waitFor();
    assert.deepEqual(errors,[]);assert.deepEqual(other,[]);
  }finally{await browser.close()}
})().catch(e=>{console.error(e.message.replace(/http:\/\/127\.0\.0\.1:\d+\/form\/[a-f0-9]+/g,'{local}'));process.exitCode=1});

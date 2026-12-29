// 浏览器只打开仓库中的演示文件。所有输出进入独立的、被 Git 忽略的目录。
const {chromium, firefox, webkit} = require('playwright');
const axe = require('axe-core');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {createHash} = require('node:crypto');
const root=path.resolve(__dirname,'..');
const mode=process.argv[2] || 'both';
assert.ok(['cards','tour','both'].includes(mode));
const base=path.join(root,'test-results');
fs.mkdirSync(base,{recursive:true});
const out=fs.mkdtempSync(path.join(base,mode+'-'));
const routes={cards:'examples/cards/project/cards.html',tour:'examples/tour.html'};
const sources=Object.keys(routes).filter(n=>mode==='both'||mode===n);
const fingerprints=()=>Object.fromEntries(sources.map(n=>[n,createHash('sha256').update(
    fs.readFileSync(path.join(root,routes[n]))).digest('hex')]));
const report={playwright:require('playwright/package.json').version,
  axe:axe.version, before:fingerprints(), runs:[], status:'incomplete'};
const btn=(p,name)=>p.getByRole('button',{name,exact:true});
const flat=s=>s.trim().replace(/\s+/g,' ');
const store=()=>fs.writeFileSync(path.join(out,'result.json'),JSON.stringify(report,null,2)+'\n');
console.log(path.relative(root,out));
function driver(p,run) {
  const press=async name=>{
    const n=btn(p,name);await n.waitFor();
    if(run.touch)await n.tap(); else await n.click();
  };
  const shot=async tag=>{
    const file=run.page+'-'+run.browser+'-'+run.width+'-'+tag+'.png';
    await p.screenshot({path:path.join(out,file),fullPage:true,animations:'disabled'});
    run.shots.push({file,height:await p.evaluate(()=>document.documentElement.scrollHeight)});
  };
  async function inspect(tag, scan=true) {
    const doc=await p.evaluate(()=>({
      width:innerWidth,height:innerHeight,dpr:devicePixelRatio,
      overflow:Math.max(document.documentElement.scrollWidth,document.body.scrollWidth)-innerWidth,
      clipped:[...document.querySelectorAll('button,select,textarea,a,label')].filter(n=>{
        const b=n.getBoundingClientRect();
        return b.width && (b.left<-.5 || b.right>innerWidth+.5 ||
          (n.tagName!=='LABEL' && (b.height<24 || b.width<24)));
      }).map(n=>n.innerText.slice(0,30))
    }));
    assert.equal(doc.width,run.width);
    assert.ok(doc.overflow<=0,tag+JSON.stringify(doc));
    assert.deepEqual(doc.clipped,[],tag+JSON.stringify(doc));
    let controls=0;
    for (const [selector,role] of [['button:visible','button'],['a:visible','link']]) {
      const nodes=p.locator(selector);
      for(let i=0;i<await nodes.count();i++){
        const el=nodes.nth(i),name=flat(await el.innerText());
        assert.ok(name.length>0);
        assert.ok(await el.and(p.getByRole(role,{name})).count()===1,tag+' '+name);
        controls++;
      }
    }
    const record={tag,...doc,controls};
    if(scan){
      if(!await p.evaluate(()=>!!window.axe))await p.addScriptTag({content:axe.source});
      const axeResult=await p.evaluate(async()=>{
        const r=await window.axe.run();
        return {violations:r.violations.map(x=>[x.id,x.impact,x.nodes.map(n=>n.target)]),
            incomplete:r.incomplete.map(x=>x.id)};
      });
      Object.assign(record,axeResult);
      assert.deepEqual(record.violations,[],tag+JSON.stringify(record.violations));
    }
    run.inspections.push(record);
  }
  async function focus(name) {
    await p.waitForFunction(()=>{const b=document.activeElement.getBoundingClientRect();
      return b.bottom>0 && b.top<innerHeight;},null,{timeout:2500});
    const active=await p.evaluate(()=>{
      const a=document.activeElement,r=a.getBoundingClientRect(),css=getComputedStyle(a);
      const mid=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
      return {name:(a.tagName==='SELECT'?a.selectedOptions[0].textContent:(a.innerText||a.id)).trim(),visible:css.outlineStyle!=='none'&&parseFloat(css.outlineWidth)>0,
        topmost:a===mid||a.contains(mid)};
    });
    assert.ok(active.name.includes(name)&&active.visible&&active.topmost,JSON.stringify(active));
    run.keys.push(active.name);
  }
  return {press,shot,inspect,focus};
}

async function cards(p,run) {
  const {press,shot,inspect,focus}=driver(p,run);
  const field=p.getByRole('textbox',{name:'题目与答案'});
  const raw=await field.inputValue();
  const status=s=>p.locator("section:visible").getByText(s,{exact:true}).waitFor();
  const end=async (n,k)=>status('本轮 '+n+' 题，已掌握 '+k+' 题，待练 '+(n-k)+' 题。');
  await inspect('输入样题');await shot('entry');
  await p.keyboard.press('Tab'); await focus('pairs');
  await p.keyboard.press('Tab'); await focus('开始自测');
  await p.keyboard.press('Enter');await focus('查看答案');
  await status('第 1 / 3 题');
  assert.ok(!await p.getByText('标准大气压下。',{exact:true}).isVisible());
  await inspect('答案隐藏');
  await p.keyboard.press('Enter');await focus('还要再练');
  await status('标准大气压下。');
  await inspect('揭示答案');await shot('answer');
  await p.keyboard.press('Enter');await focus('查看答案');
  for (const i of [2,3]){
    await status('第 '+i+' / 3 题');
    await p.keyboard.press('Enter');await focus('还要再练');
    await p.keyboard.press('Tab');await focus('已经掌握');
    await p.keyboard.press('Enter');
  }
  await end(3,2);await focus('只练错题');await inspect('一题待重练');await shot('review');
  await press('只练错题');await status('第 1 / 1 题');
  await status('水在什么条件下约 100 ℃ 沸腾？');
  await press('查看答案');await press('已经掌握');await end(1,1);
  await inspect('重练完成');await shot('done');
  await press('再练一轮');await status('第 1 / 1 题');
  await press('返回编辑');assert.equal(await field.inputValue(),raw);
  run.steps.push('三题用键盘完成 2+1，重练只出现第一题，改判后 1+0，再练和编辑可用');
  const fixed='第一题\t甲\n\n第二题｜乙';
  for(const [index,[input,diagnostic]] of [
      [' \n ','至少填写'], ['第一题\t甲\n\n第二题','第 3 行'],
      ['A\tB\tC','第 1 行'], ['A｜ ','第 1 行'], ['｜B','第 1 行']].entries()) {
    await field.fill(input);
    await press('开始自测');
    const text=await p.getByRole('alert').innerText();
    assert.ok(text.includes(diagnostic)&&text.includes('保留')&&text.includes('修改'));
    assert.equal(await field.inputValue(),input);
    assert.ok(await field.evaluate(e=>e===document.activeElement));
    await inspect('输入错误 '+index,index===1);
    if(index===1)await shot('error');
    await field.fill(fixed);await press('开始自测');
    for(const a of ['甲','乙']){
      await press('查看答案');await status(a);await press('已经掌握');
    }
    await end(2,2);
    if(index===1){await inspect('修正后完成');await shot('recover')}
    await press('返回原题');
    assert.equal(await field.inputValue(),fixed);
    run.steps.push('原文保留并可修正后完成 2 题 · '+text);
  }
  const long='晨读'.repeat(180)+'A'.repeat(130);
  await field.fill(long+'\t'+long+'！');
  await press('开始自测');await press('查看答案');
  await status(long+'！');await inspect('长文本');
  await press('已经掌握');await end(1,1);
  await p.reload();assert.equal(await field.inputValue(),raw);
  assert.equal(await p.evaluate(()=>[localStorage,sessionStorage].reduce((m,s)=>m+s.length,0)),0);
  run.steps.push('长文本不溢出。刷新恢复原样题，浏览器本地存储和会话存储均为空');
}

async function tour(p,run,url) {
  const {press,shot,inspect,focus}=driver(p,run);
  const pad=n=>String(n).padStart(2,'0');
  const select=p.getByRole('combobox',{name:'跳到'});
  async function ready(k,n) {
    await p.waitForFunction(([k,n])=>document.getElementById(k).getAttribute('aria-pressed')==='true' &&
      document.getElementById('select').value===String(n) &&
      document.getElementById('position').textContent.startsWith('回放 '+String(n).padStart(2,'0')+' /'),[k,n]);
  }
  async function record(k,n){
    await ready(k,n);
    const raw=fs.readFileSync(path.join(root,'examples',k,'reports',pad(n)+'.md'),'utf8');
    const rows=s=>s.trim().split('\n').filter(l=>/^\| 0[0-6] /.test(l)).map(l=>l.split('|').slice(1,-1).map(x=>x.trim()));
    assert.equal(await p.locator('#raw').textContent(),raw);
    const observed=await p.locator('#rows tr').evaluateAll(trs=>trs.map(tr=>[...tr.children].map(c=>c.textContent)));
    assert.deepEqual(observed,rows(raw));
    const acts=await p.locator('#actions div').evaluateAll(ns=>ns.map(n=>[n.firstChild.textContent,n.lastChild.textContent]));
    assert.equal(acts.length,2);
    for (const [a,b] of acts)assert.ok(raw.includes('**'+a+'**。'+b));
    if(n>1){
      const previous=rows(fs.readFileSync(path.join(root,'examples',k,'reports',pad(n-1)+'.md'),'utf8'));
      const changed=observed.filter((r,i)=>r.join()!==previous[i].join()).map(r=>r[0].slice(0,2));
      const badges=await p.locator('tr.changed th').allTextContents();
      assert.deepEqual(badges.map(b=>b.slice(0,2)),changed);
    }
    assert.equal(await btn(p,'上一条').isDisabled(),n===1);
    assert.equal(await btn(p,'下一条').isDisabled(),n===(k==='cards'?9:10));
    run.steps.push(k+'/'+n+' 全表、两条方向和原文一致');
  }
  await record('cards',1);
  await inspect('起点');await shot('start');
  await p.keyboard.press('Tab');await focus('A · 离线自测卡');
  await p.keyboard.press('Tab');await focus('B · 借阅台账');
  await p.keyboard.press('Enter');await ready('library',1);
  await p.keyboard.press('Tab');
  if(run.width>830){
    await focus('从旧代码接入');
    await p.keyboard.press('Tab');await focus('补齐旧数据语义');
    await p.keyboard.press('Enter');
  }else{
    await focus('从旧代码接入');
    await p.keyboard.press('ArrowDown');await p.keyboard.press('Enter');
  }
  await ready('library',2);
  await press('上一条');await record('library',1);
  await press('下一条');await ready('library',2);
  await p.reload();await ready('library',2);
  await p.goBack();await ready('library',1);
  await p.goForward();await ready('library',2);
  for(const [k,label,count] of [['cards','A · 离线自测卡',9],['library','B · 借阅台账',10]]) {
    await press(label);await ready(k,1);
    for(let n=1;n<=count;n++) {
      if(n>1){
        if(run.width<=830)await select.selectOption(String(n));
        else await p.locator('#timeline button').nth(n-1).click();
      }
      await record(k,n);
      const main=(k==='cards'&&n===4)||(k==='library'&&n===8);
      const last=n===count;
      if (main||last){
        await inspect(k+' · '+n);
        await shot(k+'-'+n);
        const summary=p.locator('summary');
        if(run.touch)await summary.tap();else{
          await p.locator('#next:not(:disabled),#prev:not(:disabled)').last().focus();
          await p.keyboard.press('Tab');await focus('展开本轮原始报表与判断依据');
          await p.keyboard.press('Enter');
        }
        await p.locator('#raw').waitFor();
        await inspect('完整报告 '+k+' '+n,main);
        await summary.click();
        assert.equal(await p.locator('#raw').isVisible(),false);
      }
    }
  }
  await p.goto(url+'#cards/04');await record('cards',4);
  await p.goto(url+'#library/123');
  await p.getByRole('alert').waitFor();
  assert.match(await p.getByRole('alert').textContent(),/找不到.*不受影响/);
  await inspect('无效位置');await shot('error');
  await press('回到案例起点');
  await p.locator('#warning').waitFor({state:'hidden'});await record('cards',1);
  await press('下一条');await record('cards',2);
  await inspect('恢复后');await shot('recover');
  assert.equal(await p.evaluate(()=>[localStorage,sessionStorage].reduce((m,s)=>m+s.length,0)),0);
  run.steps.push('键盘、触控或鼠标、刷新、前进后退、坏地址恢复和只读存储均已核对');
}

async function main(){
  for(const [browserName,engine,options,sizes] of [
    ['chrome',chromium,{channel:'chrome'},[1440,375,320]],
    ['firefox',firefox,{},[1440,320]],['webkit',webkit,{},[1440,375]]]) {
    const browser=await engine.launch(options);
    try {
      for(const width of sizes)for (const page of sources){
        const run={page,browser:browserName,version:browser.version(),width,touch:width<600,
          mobile:width<600&&browserName!=='firefox',keys:[],steps:[],shots:[],
          inspections:[],network:[],errors:[],status:'incomplete'};
        report.runs.push(run);
        const ctx=await browser.newContext({viewport:{width,height:width===320?710:900},
          hasTouch:run.touch,isMobile:run.mobile,offline:true,
          reducedMotion:'reduce',locale:'zh-CN',serviceWorkers:'block'});
        try {
          const p=await ctx.newPage();
          p.setDefaultTimeout(5000);
          p.on('pageerror',e=>run.errors.push(e.message));
          p.on('console',m=>{if(m.type()==='error')run.errors.push(m.text())});
          p.on('request',r=>{if(!r.url().startsWith('file:'))run.network.push(r.url())});
          const url=pathToFileURL(path.join(root,routes[page])).href;
          await p.goto(url);
          await (page==='cards'?cards:tour)(p,run,url);
          assert.deepEqual(run.network,[]);
          assert.deepEqual(run.errors,[]);
          run.status='pass';console.log(page,browserName,width,'pass');
        } finally {await ctx.close();store()}
      }
    } finally {await browser.close()}
  }
  report.after=fingerprints();assert.deepEqual(report.before,report.after);
  report.status='pass';store();
}
main().catch(e=>{console.error(e);process.exitCode=1});

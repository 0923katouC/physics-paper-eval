// Offline browser and numeric consistency checks. Run on a local copy only.
const { chromium } = require('playwright');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const target = process.argv[2] || path.resolve(__dirname,'../paired-comparison.html');
const out = process.argv[3];
(async()=>{
 const browser = await chromium.launch({headless:true,executablePath:process.env.CHROME || undefined,
    args:['--disable-background-networking','--no-first-run','--disable-sync']});
 try{
  const page=await browser.newPage({offline:true,viewport:{width:1120,height:900}});
  page.setDefaultTimeout(5000);
  const errors=[];
  page.on('pageerror',e=>errors.push(String(e)));
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('network activity')});
  await page.goto(pathToFileURL(path.resolve(target)).href);
  assert.deepEqual(errors,[]);
  async function select(view){await page.locator('button[data-show="'+view+'"]').click()}
  assert.equal(await page.locator('#summary tr').count(),3);
  assert.equal(await page.locator('#fieldTable tr').count(),12);
  assert.equal(await page.locator('#journalTable tr').count(),34);
  assert.equal(await page.locator('#scopeTable tr').count(),2);
  const answer=await page.evaluate(()=>{
    let checked=0,bad=[];
    for (const model of ['codex','repeat','levels'].filter(k=>k in db)){
      source=db[model];
      for(const r of source.records){
        for (const a of source.arms){
          const item=r[a];if(!item.q)continue;
          const evaln=numberAt(item.values.map(Number),a);
          checked++;
          if(Math.abs(evaln.q-(+item.q))>1e-8 ||
              (r.panel==='main'&&Math.abs(evaln.p-(+item.p_AB))>1e-8)) bad.push([model,r.id,a]);
        }
      }
    }
    source=db.codex;
    return {checked,bad};
  });
  console.log('Independent JS check',answer.checked,answer.bad.length);
  assert.deepEqual(answer.bad,[]);
  await select('single');
  assert.equal(await page.textContent('#q'),'80.0');
  await page.locator('#reset').click();
  assert.equal(await page.textContent('#q'),'—');
  await page.locator('#demo').click();
  await page.locator('#inS').fill('90');
  assert.equal(await page.textContent('#q'),'82.9');
  await page.selectOption('#arm','new');
  assert.equal(await page.textContent('#q'),'82.4');
  await page.locator('#inS').fill('120');
  assert.equal(await page.textContent('#q'),'—');
  await page.locator('#demo').click();
  await select('byjournal');
  await page.locator('button[data-journal="PRD"]').click();
  assert.equal(await page.inputValue('#journal'),'PRD');
  assert.equal(await page.inputValue('#cohort'),'main');
  await page.locator('button[data-open="old"]').first().click();
  assert.ok((await page.textContent('#loaded')).length>3);
  if(await page.locator('#reader option').count()>1) await page.selectOption('#reader','repeat');
  await select('byfield');
  await page.selectOption('#fieldMetric','gap');
  await page.locator('button[data-field]').first().click();
  assert.ok((await page.textContent('#resultCount')).includes('40 篇'));
  await page.selectOption('#cohort','scope');
  assert.ok((await page.textContent('#resultCount')).includes('144 篇'));
  await page.selectOption('#decision','split');
  await page.locator('#query').fill('no_match_key_!0000');
  assert.equal(await page.locator('.entry').count(),0);
  await page.locator('#query').fill('');
  await page.selectOption('#decision','all');
  await page.selectOption('#cohort','main');
  await page.selectOption('#reader','codex');
  assert.ok((await page.textContent('#resultCount')).includes('480 篇'));
  await page.locator('#next').click();
  assert.ok((await page.textContent('#resultCount')).includes('第 7 至'));
  await page.locator('#prev').click();
  if(await page.locator('option[value=levels]').count()){
    await page.selectOption('#reader','levels');
    assert.equal(await page.textContent('#testYear'),'2022');
    await select('single');
    assert.equal(await page.inputValue('#arm'),'level');
    await page.locator('#demo').click();
    assert.equal(await page.textContent('#q'),'75.0');
    await page.locator('#inS').fill('7');
    assert.equal(await page.textContent('#q'),'—');
    await select('cases');
    assert.ok((await page.textContent('#resultCount')).includes('480 篇'));
    await page.locator('button[data-open="level"]').first().click();
    assert.ok((await page.inputValue('#inS'))<=6);
    await page.selectOption('#arm','old');
    assert.ok((await page.inputValue('#inS'))>6||!(await page.inputValue('#inS')));
    await page.selectOption('#reader','codex');
    assert.equal(await page.textContent('#testYear'),'2023');
  }
  if(out)fs.mkdirSync(out,{recursive:true});
  for (const width of [1120,768,390,320]){
    await page.setViewportSize({width,height:910});
    for(const id of ['overall','byfield','byjournal','single','cases']){
      await select(id);
      const scroll=await page.evaluate(()=>document.documentElement.scrollWidth);
      assert.ok(scroll<=width+1,[width,id,scroll].join(' '));
      if(out&&(width===1120||width===390)){
        await page.screenshot({path:path.join(out,id+'-'+width+'.png'),fullPage:false});
      }
    }
  }
  console.log('Offline controls, all views and four widths checked',errors);
  assert.deepEqual(errors,[]);
 }finally{
  await browser.close();
 }
})().catch(err=>{console.error(err);process.exitCode=1});

// Run with Node, Playwright and Chromium. The file and browser operate offline.
const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const path=require('node:path'), assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME || undefined,args:['--disable-background-networking','--no-first-run','--disable-sync']});
 try{
 const ctx=await browser.newContext({viewport:{width:1100,height:1000},offline:true});
 const page=await ctx.newPage();
 const errors=[];
 page.on('pageerror',e=>errors.push(''+e));
 await page.goto(pathToFileURL(path.join(root,'calculator.html')).href);
 if(errors.length){console.log(errors);throw Error("script load");}
 await page.locator('button[data-tab=scope]').click();
 await page.locator('#excerpt').fill('The first-order corrections to the conserved energy and angular momentum for bound polar orbits in rotating black hole spacetimes modify the radiation-driven inspiral.');
 let scope=await page.evaluate(()=>scoped());
 console.log("Four candidates",scope.labels,scope.pc);
 assert.equal(scope.pj.length,4);
 assert.ok(Math.abs(scope.pj.reduce((t,x)=>t+x,0)-1)<1e-8);
 await page.locator('button[data-tab=predict]').click();
 const read=id=>page.locator('#'+id).textContent({timeout:2000});
 assert.deepEqual(errors,[]);
 assert.equal(await read('q'),'80.0');
 assert.ok((await read('rawOnly')).includes('B 26.6%'));
 assert.ok((await read('pairdata')).includes('53/72'));
 assert.ok((await read('paired')).includes('PRD 59.5%'));
 await page.locator('#cat').selectOption('quant-ph');
 await page.locator('button[data-tab=scope]').click();
 assert.ok((await read('scopeError')).includes('请选择')||(await read('scopeError')).includes('请先选择'));
 assert.equal(await read('focusResult'),'');
 await page.locator('button[data-tab=predict]').click();
 await page.locator('#cat').selectOption('gr-qc');
 await page.locator('#clearPanel').click();
 assert.equal(await read('q'),'—');
 await page.locator('#example').click();
 await page.locator('#xS').fill('90');
 assert.equal(await read('q'),'82.4');
 await page.locator('button[data-tab=review]').click();
 await page.evaluate(()=>{for(let e of document.querySelectorAll('#review input[type=number]'))e.value='80'; full()});
 assert.ok((await read('resultFull')).includes('80.0 分'));
 await page.locator('#absOnly').check();
 assert.ok(!(await read('resultFull')).includes('80.0 分'));
 await page.locator('button[data-tab=cases]').click();
 await page.locator('#hit').selectOption('skip');
 assert.ok((await read('count')).includes('共 2 篇'));
 await page.locator('#hit').selectOption('0');
 const label=await read('count');
 await page.locator('#list button').first().click();
 assert.notEqual(await read('q'),'—');
 const all=await page.evaluate(()=>records.length);
 console.log("All cases",all);
 assert.equal(all,951);
 assert.equal(await page.evaluate(()=>records.filter(r=>r.q).length),949);
 let mismatches=await page.evaluate(()=>{
   const failures=[];
   for(const r of records.filter(a=>a.q)){
     $("cat").value=r.category;
     $("sample").value=r.split==="test"?"panel":"population";
     setPanel(r.values);
     if(r.words){
        $("focusCat").value=r.category;
        replayed=r;
        const ev=scoped();
        const prob=r.split==="matched"?ev.pj:ev.pc;
        if(ev.labels[prob.indexOf(Math.max(...prob))]!==r.first||Math.abs(Math.max(...prob)-(+r.first_prob))>1e-9||$("focusQ").textContent!==fixed(+r.q))failures.push([r.blind,Math.max(...prob),r.first_prob,r.first]);
        continue;
     }
     let row=$("top").rows[0];
     if(row.cells[0].textContent!==r.first||row.cells[2].textContent!==percent(+r.first_prob)||$("q").textContent!==fixed(+r.q)||$("adj").textContent!==fixed(+r.q_adj))failures.push([r.blind,$("q").textContent,r.q,row.cells[0].textContent,r.first]);
   }
   return failures;
 });
 console.log('Mismatches',mismatches.length,JSON.stringify(mismatches.slice(0,3)));
 assert.deepEqual(mismatches,[]);
 for(const width of [320,390,768,1100]){
   await page.setViewportSize({width,height:880});
   for (const name of ['predict','scope','review','cases']){
     await page.locator('button[data-tab='+name+']').click();
     const w=await page.evaluate(()=>document.documentElement.scrollWidth);
     assert.ok(w<=width+1,[width,name,w].join(' '));
   }
 }
 console.log('Offline UI checks',label,'page errors',errors);
 assert.deepEqual(errors,[])
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})

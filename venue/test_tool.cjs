// Offline interaction and numeric parity on every input supplied in a private test file.
const assert=require("node:assert/strict");
const {chromium}=require("playwright");
const {pathToFileURL}=require("node:url");
const fs=require("node:fs"),path=require("node:path");
const target=path.resolve(process.argv[2]||"venue-calculator.html");
const tmp=process.argv[3];
if(!tmp)throw Error("Select a temporary output folder outside the repository.");
fs.mkdirSync(tmp,{recursive:true});
const vectors=process.argv[4]?JSON.parse(fs.readFileSync(process.argv[4],"utf8")):[];
const close=(a,b,tol=1e-9)=>assert.ok(Math.abs(a-b)<tol,a+" vs "+b);
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME||undefined,headless:true,
    args:["--disable-background-networking","--no-first-run","--disable-sync"]});
  try{
    const page=await browser.newPage({offline:true,viewport:{width:1180,height:950}});
    const errors=[];
    page.setDefaultTimeout(6500);
    page.on("pageerror",e=>errors.push(e.message));
    page.on("request",r=>{if(/^https?:/.test(r.url()))errors.push("network "+r.url())});
    await page.goto(pathToFileURL(target).href);
    assert.equal(await page.evaluate(async()=>{await lexReady;return !!lex}),true);
    const cat=page.locator("#cat");
    assert.equal(await cat.locator("option").count(),26);
    assert.equal(await page.locator("#q").innerText(),"80.00");
    assert.equal(await page.locator("#method").inputValue(),"scores");
    await page.screenshot({path:path.join(tmp,"opening.png"),fullPage:true});
    const names=await page.evaluate(()=>Object.keys(fields));
    let delta=0,checked=0;
    for(let i=0;i<vectors.length;i+=36){
      const chunk=vectors.slice(i,i+36);
      const a=await page.evaluate(xs=>xs.map(({c,v,t})=>infer(c,v,t)),chunk.map(({c,v,t})=>({c,v,t})));
      a.forEach((obs,index)=>{
        const truth=chunk[index].r;
        close(truth.q,obs.q);
        assert.deepEqual(Object.keys(obs.methods),Object.keys(truth.methods));
        for(const [k,v] of Object.entries(truth.methods)){
          const q=obs.methods[k];
          delta=Math.max(delta,Math.abs(q.p_AB-v.p_AB));
          close(q.p_AB,v.p_AB,1e-7);
          assert.equal(q.first,v.first);
          for(const [name,p] of Object.entries(q.candidates)){
            delta=Math.max(delta,Math.abs(p-v.candidates[name]));close(p,v.candidates[name],1e-7);
          }
        }
        checked++;
      });
    }
    const text="compact black hole binary merger gravitational radiation horizon relativistic curvature spacetime ".repeat(6);
    await page.locator("#words").fill(text);
    assert.equal(await page.locator("#save").isDisabled(),true);
    await page.locator("#apply").click();
    assert.equal(await page.locator("#method").inputValue(),"combined");
    await page.locator("#pairs summary").click();
    await page.locator("#one").selectOption("PRD");await page.locator("#two").selectOption("PRD");
    assert.ok((await page.locator("#pairResult").innerText()).includes("不同"));
    await page.locator("#two").selectOption("PRL");
    const p=await page.evaluate(()=>current.methods.combined.candidates);
    assert.ok((await page.locator("#pairResult").innerText()).includes((100*p.PRD/(p.PRD+p.PRL)).toFixed(1)+"%"));
    await page.locator("#coeff summary").click();
    assert.equal(await page.locator("#contrib tbody tr").count(),11);
    const [dl]=await Promise.all([page.waitForEvent("download"),page.locator("#save").click()]);
    const out=JSON.parse(fs.readFileSync(await dl.path(),"utf8"));
    assert.equal(out.selected,"combined");assert.ok(!JSON.stringify(out).includes("gravitational radiation"));
    const [latest]=await Promise.all([page.waitForEvent("download"),page.locator("#latest").click()]);
    assert.equal(fs.readFileSync(await latest.path(),"utf8"),await page.evaluate(()=>cfg.updated));
    await page.locator('button[aria-controls="guide"]').click();
    await page.locator("#guide details").last().locator("summary").click();
    const [rubric]=await Promise.all([page.waitForEvent("download"),page.locator("#rubric").click()]);
    await page.locator('button[aria-controls="calc"]').click();
    assert.ok(fs.readFileSync(await rubric.path()).equals(fs.readFileSync(path.resolve(__dirname,"../prompts/physics-paper-eval-v2.2.txt"))));
    await page.locator("#words").fill("Submitted to PRL");
    await page.locator("#apply").click();assert.equal(await page.locator("#method option").count(),2);
    assert.ok((await page.locator("#decision").innerText()).includes("出处"));
    const scores=page.locator("#score-I3");
    await scores.fill("101");await page.locator("#apply").click();assert.ok(await page.locator("#save").isDisabled());
    await page.locator("#reset").click();
    const upload=async(name,x)=>page.locator("#inputFile").setInputFiles({
      name,mimeType:"application/json",buffer:Buffer.from(JSON.stringify(x))});
    await page.locator("#importBox summary").click();
    await upload("review.json",{record:{alias:"local",values:[80,81,78,83,85,86,97],flag:"R"}});
    await page.waitForFunction(()=>document.getElementById("score-I3").value==="78");
    await upload("card.json",{alias:"other",items:[text]});
    await page.waitForFunction(()=>document.getElementById("error").textContent.includes("不一致"));
    await upload("card.json",{alias:"local",items:[text]});
    await page.waitForFunction(()=>document.getElementById("words").value.includes("binary"));
    await page.locator("#apply").click();
    assert.ok((await page.locator("#decision").innerText()).includes("识别风险"));
    await page.locator("#reset").click();
    for(const c of names){
      await cat.selectOption(c);await page.locator("#apply").click();
      assert.ok(await page.evaluate(()=>[...document.querySelectorAll("svg text")].every(t=>{
        const box=t.getBBox(),svg=t.ownerSVGElement.viewBox.baseVal;
        return box.x>=-1 && box.x+box.width<=svg.width+1 && box.y>=0 && box.y+box.height<=svg.height+1;
      })),c);
    }
    const navigate=async id=>page.locator("button[aria-controls="+id+"]").click();
    await navigate("explore");
    const n=await page.evaluate(()=>cfg.cases.length);
    assert.ok((await page.locator("#caseSummary").innerText()).includes(n+" 篇"));
    await page.locator("#forward").click();assert.ok((await page.locator("#count").innerText()).includes("2 /"));
    await page.locator("#back").click();
    await page.locator("#journal").selectOption("PRL");
    await page.locator("#mistake").selectOption("group_change=-1");
    const expected=await page.evaluate(()=>cfg.cases.filter(r=>r.journal==="PRL"&&r.q&&r.group_change==="-1").length);
    assert.ok((await page.locator("#caseSummary").innerText()).startsWith("共 "+expected+" 篇"));
    await page.locator("#journal").selectOption("");await page.locator("#mistake").selectOption("");
    await page.locator("#lookup").fill("xx-missing");
    assert.equal(await page.locator("#caseList .case").count(),0);
    await page.locator("#lookup").fill("");
    for(const width of [320,390,820,1050]){
      await page.setViewportSize({width,height:870});
      for(const view of ["explore","guide","calc"]){
        await navigate(view);
        if(view==="guide")await page.locator("#guide details").evaluateAll(xs=>xs.forEach(x=>x.open=true));
        if(view==="calc"){
          await cat.selectOption("astro-ph.HE");await page.locator("#apply").click();
        }
        await page.evaluate(()=>document.fonts.ready);
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),view+" width "+width);
        if(width===390||width===1050)await page.screenshot({path:path.join(tmp,view+"-"+width+".png"),fullPage:view!=="guide"});
      }
    }
    assert.deepEqual(errors,[]);
    console.log("All views, filters, risk, local import/export, rubric and narrow layouts OK. Rows",n,
      "independently checked inputs",checked,"max |JS-Python|",delta);
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

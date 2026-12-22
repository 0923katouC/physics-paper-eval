// Usage: node scripts/export_report.cjs path/to/report.html docs/report.zh.pdf
const {chromium}=require("playwright");
const path=require("node:path");
const {pathToFileURL}=require("node:url");
async function main(){
  const options={headless:true, args:["--disable-background-networking","--no-first-run","--disable-sync"]};
  if(process.env.CHROME)options.executablePath=process.env.CHROME;
  const browser=await chromium.launch(options);
  try{
    const context=await browser.newContext({offline:true});
    const page=await context.newPage();
    await page.goto(pathToFileURL(path.resolve(process.argv[2])).href);
    await page.emulateMedia({media:"print"});
    await page.evaluate(()=>document.fonts.ready);
    const sizes=await page.evaluate(()=>Array.from(document.querySelectorAll("section")).map((p,i)=>{
      const y=p.getBoundingClientRect();
      const h=p.querySelector("footer").getBoundingClientRect();
      return {page:i+1, overflow:Math.round(h.bottom-y.bottom+48),
              spare:Math.round(h.top-p.firstElementChild.getBoundingClientRect().bottom),
              width:p.scrollWidth-p.clientWidth};
    }));
    console.log(sizes);
    if(sizes.some(x=>x.overflow>1||x.width>1))throw new Error("Overflow in report");
    await page.pdf({path:path.resolve(process.argv[3]),preferCSSPageSize:true,printBackground:true,
                    tagged:true,outline:true,displayHeaderFooter:false});
  }finally{
    await browser.close();
  }
}
main().catch(e=>{console.error(e);process.exitCode=1})

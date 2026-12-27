"use strict";
const $=id=>document.getElementById(id),cfg=JSON.parse($("config").textContent);
const {fields,classes,keys,w,parameters:fit,labels}=cfg;
const names={v22:"基准 · 只用总分",scores:"领域与七项",combined:"领域、七项与主题",scope:"只调整组内刊名"};
const short={v22:"总分基准",scores:"分项校准",combined:"联合模型",scope:"组内调整"};
const risk=new RegExp(cfg.risk,"i"), pct=x=>(100*x).toFixed(1)+"%";
const sum=x=>x.reduce((s,v)=>s+v,0),high=j=>classes[j]!=="C";
const rank=v=>Object.keys(v).sort((a,b)=>v[b]-v[a]||(a<b?-1:a>b?1:0));
const opt=(id,label,v)=>$(id).add(new Option(label,v));
function el(tag,text,css){
  const x=document.createElement(tag);
  if(text!==undefined)x.textContent=text;
  if(css)x.className=css;
  return x;
}
function table(head,rows,selected=-1){
  const t=el("table"),hd=el("thead"),h=el("tr"),body=el("tbody");
  for(const v of head){const n=el("th",v);n.scope="col";h.append(n)}
  hd.append(h);t.append(hd,body);
  rows.forEach((r,i)=>{
    const tr=el("tr");if(i===selected)tr.className="picked";
    for(const v of r)tr.append(el("td",v));
    body.append(tr);
  });
  return t;
}
function download(filename,text,type){
  const a=el("a"),u=URL.createObjectURL(new Blob([text],{type}));
  a.download=filename;a.href=u;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);
}
let lex,stop,remove,clean,current,imported;
const lexReady=(async()=>{
  try{
    const bs=Uint8Array.from(atob($("lexicon").textContent.trim()),c=>c.charCodeAt(0));
    const stream=new Blob([bs]).stream().pipeThrough(new DecompressionStream("gzip"));
    lex=await new Response(stream).json();
    stop=new Set(lex.preprocess.stop);
    remove=new RegExp(lex.preprocess.omit,"gi");clean=new RegExp(lex.preprocess.clean,"gi");
    $("lexicon").textContent="";
    $("topicStatus").textContent="输入节选可比较主题模型。无节选时只用评分。";
  }catch(e){lex=null;$("topicStatus").textContent="此浏览器无法加载词表。评分计算仍可用。"}
})();
function counts(s){
  const text=s.replace(clean," ").replace(remove," ").toLowerCase(),result=new Map();
  for(const item of text.matchAll(/(?<![\p{L}\p{N}_])[a-z]{3,}(?![\p{L}\p{N}_])/gu)){
    const t=item[0],f=Object.hasOwn(lex.preprocess.spelling,t)?lex.preprocess.spelling[t]:t;
    if(!stop.has(f))result.set(f,(result.get(f)||0)+1);
  }
  return [...result].sort(([a],[b])=>a<b?-1:a>b?1:0);
}
function logits(words,m){
  const x=m.bias.map(()=>0);
  let norm=0,hits=0;
  for(const [k,t] of words){
    if(!Object.hasOwn(m.terms,k))continue;
    const a=m.terms[k],v=a[0]*(1+Math.log(t));norm+=v*v;
    x.forEach((_,i)=>{x[i]+=v*a[i+1]});hits+=t;
  }
  const weight=Math.sqrt(norm)||1,s={[m.labels[0]]:0};
  x.forEach((v,i)=>{s[m.labels[i+1]]=m.bias[i]+v/weight});
  return [s,hits];
}
function textFeatures(s,cat){
  if(!s.trim()||!lex)return null;
  const words=counts(s),[g,ng]=logits(words,lex.joint),[local,nl]=logits(words,lex.local[cat]);
  if(ng<20||nl<5)return null;
  for(const j in local)local[j]=Number(local[j].toFixed(8));
  const shares=fit.shares[cat];
  const mass=side=>Math.log(sum(Object.keys(shares).filter(j=>high(j)===side).map(j=>shares[j]*Math.exp(local[j]))));
  return {joint:Number((g.AB-g.C).toFixed(8)),local,localDiff:mass(true)-mass(false)};
}
function infer(cat,values,text){
  if(!Object.hasOwn(fields,cat))throw Error("请先选择主分类。");
  if(values.length!==7||!values.every(v=>Number.isInteger(v)&&v>=0&&v<=100))throw Error("七项均需填写 0 至 100 的整数。");
  const q=sum(values.map((x,i)=>x*w[i]))/86.25,field=fields[cat],f=fit.norms.fields[field];
  const u=[q,...values].map((v,i)=>(v-f.center[i])/f.scale[i]);
  const shares=fit.shares[cat],sourceRisk=risk.test(text);
  const info=sourceRisk?null:textFeatures(text,cat),methods={},ref=fit.norms.reference;
  const features={v22:[q],scores:u};
  if(info){features.combined=[...u,info.joint,info.localDiff];features.scope=[q]}
  for(const [method,x] of Object.entries(features)){
    const model=fit.fits[method==="scope"?"v22":method];
    const parts=x.map((v,i)=>model.coef[i]*(v-model.center[i])/model.scale[i]);
    const p=1/(1+Math.exp(-(model.intercept+sum(parts)))),pr={};
    const use=method==="scope"||method==="combined";
    for(const group of [true,false]){
      const js=Object.keys(shares).filter(j=>high(j)===group);
      const mass=js.map(j=>shares[j]*Math.exp(use?fit.scope.weight*info.local[j]:0));
      const total=sum(mass);js.forEach((j,i)=>{pr[j]=(group?p:1-p)*mass[i]/total});
    }
    methods[method]={p_AB:p,p_C:1-p,J:p*100,first:rank(pr)[0],candidates:pr,
      threshold:p>=.8?"AB":p<=.2?"C":"review",components:[model.intercept,...parts]};
  }
  return {category:cat,field,values:Object.fromEntries(keys.map((k,i)=>[k,values[i]])),
    q,weight_coverage:86.25,field_n:f.n,range:[ref[0],ref[ref.length-1]],outside:q<ref[0]||q>ref[ref.length-1],
    has_text:!!info,sourceRisk,requestedText:!!text.trim(),methods};
}
function graph(v){
  const svg=$("probabilities"),js=rank(v),width=Math.floor(svg.getBoundingClientRect().width);
  if(width<150)return;
  const dy=30,top=9,base=top+dy*js.length,height=base+46;
  const left=Math.max(88,Math.min(width*.37,106)),right=width-58;
  const axis=p=>left+(right-left)*p;
  svg.setAttribute("viewBox",[0,0,width,height].join(" "));svg.setAttribute("height",height);
  svg.replaceChildren();
  function node(tag,attrs,text){
    const e=document.createElementNS("http://www.w3.org/2000/svg",tag);
    for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);
    if(text!==undefined)e.textContent=text;svg.append(e);
  }
  node("rect",{x:left,y:top,width:right-left,height:base-top,fill:"#fff"});
  const grid={stroke:"#ddd","stroke-width":.8},ticks=right-left<135?[0,.5,1]:[0,.25,.5,.75,1];
  ticks.forEach(t=>{
    node("line",{x1:axis(t),x2:axis(t),y1:top,y2:base,...grid});
    node("text",{x:axis(t),y:base+18,"text-anchor":"middle"},String(100*t));
  });
  js.forEach((j,i)=>{
    const y=top+(i+.5)*dy;
    node("line",{x1:left,x2:right,y1:y,y2:y,...grid});
    node("text",{x:left-9,y:y+4,"text-anchor":"end"},j);
    node("text",{x:width-2,y:y+4,"text-anchor":"end"},pct(v[j]));
  });
  node("rect",{x:left,y:top,width:right-left,height:base-top,fill:"none",stroke:"#000","stroke-width":1});
  js.forEach((j,i)=>node("circle",{cx:axis(v[j]),cy:top+(i+.5)*dy,r:4.7,fill:high(j)?"#164780":"#087668"}));
  node("text",{x:(left+right)/2,y:base+39,"text-anchor":"middle"},"条件概率 [%]");
  svg.setAttribute("aria-label",js.map(j=>j+" "+pct(v[j])).join("，"));
}
function pair(){
  if(!current)return;
  const pr=current.methods[$("method").value].candidates,a=$("one").value,b=$("two").value;
  const x=pr[a]/(pr[a]+pr[b]);
  $("pairResult").textContent=a===b?"请选择两本不同的期刊。":a+"　"+pct(x)+"　　 "+b+"　"+pct(1-x);
}
function display(resetPair=false){
  if(!current)return;
  const name=$("method").value,m=current.methods[name],v=m.candidates;
  $("q").textContent=current.q.toFixed(2);$("p").textContent=pct(m.p_AB);
  $("pc").textContent="C 组 "+pct(m.p_C);
  const warnings=[];
  if(current.outside)warnings.push("初评分超出校准范围，概率属于外推。");
  if(current.sourceRisk)warnings.push("节选可能含有出处线索，已停用主题预测。");
  else if(current.requestedText&&!current.has_text)warnings.push(!lex?"词表加载失败。":"有效主题词不足，已回退到评分模型。");
  if(imported?.flag==="R"||imported?.flag==="L")warnings.push("初评记录标有识别风险。");
  warnings.push(m.threshold==="review"?"待复核。两组均未达到 80% 判断阈值。":(m.threshold==="AB"?"A 或 B":"C")+" 组达到 80% 判断阈值。");
  $("decision").className="notice"+(warnings.length>1?" warn":"");$("decision").textContent=warnings.join(" ");
  graph(v);
  $("meta").textContent="蓝色为 A 或 B 组，绿色为 C 组。限定 "+current.category+" 的 "+Object.keys(v).length+
    " 本候选刊，两组先验各半。全体校准分数范围 "+current.range.map(x=>x.toFixed(1)).join(" 至 ")+"。此方向校准样本 "+current.field_n+" 篇。";
  if(resetPair){
    for(const id of ["one","two"]){$(id).replaceChildren();rank(v).forEach(j=>opt(id,j,j))}
    $("two").selectedIndex=1;
  }
  pair();
  const entries=Object.entries(current.methods);
  $("methods").replaceChildren(table(["模型","A 或 B","首选","首选概率"],entries.map(([k,x])=>
    [short[k],pct(x.p_AB),x.first,pct(x.candidates[x.first])]),entries.findIndex(([k])=>k===name)));
  const terms=["截距","总分 q",...keys,"总体主题","分类内主题"];
  $("contrib").replaceChildren(table(["特征","对数优势贡献"],m.components.map((z,i)=>[terms[i],(z>0?"+":"")+z.toFixed(3)])),
     el("p","正值使判断偏向 A 或 B，负值偏向 C。各项与截距相加后经逻辑函数换算为概率。系数只用于期刊定位，不改变学术初评分。","note"));
}
function markDirty(){
  current=null;$("report").hidden=true;$("blank").hidden=false;
  $("save").disabled=true;$("error").textContent="";
}
function calculate(){
  const values=keys.map(k=>$("score-"+k).valueAsNumber);
  try{
    current=infer($("cat").value,values,$("words").value);
    $("error").textContent="";$("blank").hidden=true;$("report").hidden=false;
    $("method").replaceChildren();
    for(const k in current.methods)opt("method",names[k],k);
    $("method").value=current.has_text?"combined":"scores";
    $("save").disabled=false;display(true);
  }catch(err){markDirty();$("error").textContent=err.message}
}
function selectPage(id){
  document.querySelectorAll("nav button").forEach(b=>{
    const key=b.getAttribute("aria-controls");b.setAttribute("aria-pressed",String(key===id));$(key).hidden=key!==id;
  });
  if(id==="calc"&&current)display();
  if(id==="explore")showCases(false);
}
const perPage=8;
let pageNo=0;
function showCases(reset=true){
  if(reset)pageNo=0;
  const f=$("field").value,j=$("journal").value,key=$("mistake").value;
  const q=$("lookup").value.trim().replace(/^arXiv:/i,"").replace(/v\d+$/,"");
  const [kind,test]=key.split("=");
  const subset=cfg.cases.filter(r=>{
    if(f&&fields[r.category]!==f||j&&r.journal!==j||q&&!r.id.includes(q))return false;
    if(!key)return true;
    if(key==="abstain")return !r.q;
    if(!r.q)return false;
    if(key==="review")return +r.combined_p_AB>.2&&+r.combined_p_AB<.8;
    if(key==="strict")return r.strict==="1";
    return r[kind]===test;
  });
  const rated=subset.filter(r=>r.q!==""),pages=Math.max(1,Math.ceil(subset.length/perPage));
  pageNo=Math.min(Math.max(pageNo,0),pages-1);
  $("caseSummary").textContent="共 "+subset.length+" 篇，可评 "+rated.length+" 篇，弃评 "+(subset.length-rated.length)+" 篇。";
  const ratio=(a,b)=>b?a+"/"+b:"—";
  const rows=["v22","combined"].map(k=>{
    const group=r=>(+r[k+"_p_AB"]>=.5)===high(r.journal);
    const confident=rated.filter(r=>+r[k+"_p_AB"]<=.2||+r[k+"_p_AB"]>=.8);
    return [short[k],ratio(rated.filter(group).length,rated.length),
      ratio(rated.filter(r=>r[k+"_first"]===r.journal).length,rated.length),
      ratio(confident.filter(group).length,confident.length),rated.length?pct(confident.length/rated.length):"—"];
  });
  $("compareTable").replaceChildren(table(["模型","分组命中","首选命中","高置信命中","覆盖率"],rows));
  const list=$("caseList");list.replaceChildren();
  if(!subset.length)list.append(el("p","此条件下没有论文。请调整筛选条件。","notice"));
  for(const r of subset.slice(pageNo*perPage,(pageNo+1)*perPage)){
    const item=el("div",undefined,"case"),top=el("div",undefined,"row between");
    top.append(el("h3",r.id+"　"+r.category),el("span","实际 "+r.journal+" · "+classes[r.journal]));
    item.append(top);
    if(r.q){
      item.append(el("p","初评 "+(+r.q).toFixed(2)+"　 ·　 A 或 B 组概率 "+pct(r.v22_p_AB)+" → "+pct(r.combined_p_AB)));
      item.append(el("p","首选 "+r.v22_first+" → "+r.combined_first+"　 ·　 联合模型"+(r.combined_correct==="1"?"分组命中":"分组误判")+
        "，"+(r.combined_exact==="1"?"刊名命中":"刊名未中"),r.combined_correct==="1"?"outcome":"miss"));
      item.append(el("p",keys.map(k=>k+" "+r[k]).join("　"),"sub"));
    }else item.append(el("p","弃评","miss"));
    item.append(el("p",r.evidence));
    const links=el("p",undefined,"row");
    for(const [url,label] of [[r.v1_url+(r.pages?"#page="+r.pages.split(",")[0]:""),r.pages?"首版第 "+r.pages+" 页":"首版全文"],[r.doi_url,"出版记录"]]){
      const a=el("a",label);a.href=url;a.target="_blank";a.rel="noopener noreferrer";links.append(a);
    }
    if(r.flag)links.append(el("span","识别风险 "+r.flag,"sub"));
    item.append(links);list.append(item);
  }
  $("count").textContent="第 "+(pageNo+1)+" / "+pages+" 页";
  $("back").disabled=pageNo===0;$("forward").disabled=pageNo+1===pages;
}
function setup(){
  for(const [cat,field] of Object.entries(fields))opt("cat",cat+"　"+field,cat);
  for(const [i,k] of keys.entries()){
    const line=el("div",undefined,"scoreLine"),label=el("label"),input=el("input");
    input.type="number";input.step="1";input.min="0";input.max="100";input.required=true;
    input.id="score-"+k;input.value="80";input.inputMode="numeric";label.htmlFor=input.id;
    label.append(el("span",k,"symbol"),document.createTextNode(labels[k]));
    line.append(label,el("span",w[i]+"%"),input);$("leaves").append(line);
  }
  opt("field","全部方向","");for(const v of new Set(Object.values(fields)))opt("field",v,v);
  opt("journal","全部期刊","");for(const j of Object.keys(classes).sort())opt("journal",j,j);
  for(const id of ["field","journal","mistake","lookup"])$(id).oninput=()=>showCases();
  $("back").onclick=()=>{pageNo--;showCases(false);$("explore").scrollIntoView()};
  $("forward").onclick=()=>{pageNo++;showCases(false);$("explore").scrollIntoView()};
  $("sheet").onsubmit=async e=>{e.preventDefault();await lexReady;calculate();if(current&&innerWidth<865)document.querySelector("aside").scrollIntoView()};
  $("sheet").oninput=markDirty;
  $("reset").onclick=()=>{
    keys.forEach(k=>$("score-"+k).value="80");$("cat").selectedIndex=0;$("words").value="";
    imported=null;$("guideMsg").textContent="";calculate();
  };
  $("one").onchange=$("two").onchange=pair;
  $("method").onchange=()=>display();
  $("save").onclick=()=>{if(current)download("venue-forecast.json",JSON.stringify({
    schema:"physics-paper-eval/v2.3",selected:$("method").value,design:"按主分类限定候选期刊，两组各半",
    ...current},null,2),"application/json")};
  $("rubric").onclick=()=>download("physics-paper-eval-v2.2.txt",cfg.prompt,"text/plain;charset=utf-8");
  $("latest").onclick=()=>download("physics-paper-eval-v2.3.txt",cfg.updated,"text/plain;charset=utf-8");
  $("promptText").textContent=cfg.prompt;$("latestText").textContent=cfg.updated;
  $("catalog").append(table(["主分类","候选刊"],Object.entries(fit.shares).map(([k,v])=>
    [k,Object.keys(v).map(j=>j+" ("+classes[j]+")").join("、")])));
  $("stats").append(table(["模型","分组命中","首选命中","分组损失"],cfg.metrics.filter(v=>v.sample==="rated").map(v=>
    [short[v.method],v.correct+"/"+v.n,v.first+"/"+v.n,Number(v.loss).toFixed(4)])));
  document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>selectPage(b.getAttribute("aria-controls")));
  $("inputFile").onchange=async e=>{
    const file=e.target.files[0];if(!file)return;
    markDirty();$("guideMsg").textContent="";
    try{
      if(file.size>1500000)throw Error("请选择单篇工作表。");
      const x=JSON.parse(await file.text()),r=x.record||x;
      if(typeof r.alias!=="string")throw Error("找不到匿名编号。");
      if(Array.isArray(r.items)&&r.items.length&&r.items.every(t=>typeof t==="string")){
        if(imported?.alias&&imported.alias!==r.alias)throw Error("匿名编号不一致。请还原示例后重新导入。");
        $("words").value=r.items.join(" ");imported=imported||{alias:r.alias};
        $("guideMsg").textContent="已导入 "+r.alias+" 的匿名证据，请核对七项及分类。";
      }else{
        if(r.task==="X")throw Error("该记录已弃评，不能代填分数。");
        if(!Array.isArray(r.values)||r.values.length!==7||!r.values.every(x=>Number.isInteger(x)&&x>=0&&x<=100))throw Error("找不到合格的七项初评分。");
        keys.forEach((k,i)=>$("score-"+k).value=r.values[i]);$("words").value="";
        imported={alias:r.alias,flag:r.flag};
        $("guideMsg").textContent="已导入 "+r.alias+" 的七项。请选择主分类，可继续导入同编号的 card.json。";
      }
    }catch(err){$("error").textContent=err.message}
    e.target.value="";
  };
  new ResizeObserver(()=>{if(current&&!$("calc").hidden)graph(current.methods[$("method").value].candidates)}).observe(document.querySelector("aside"));
  calculate();
}
setup();

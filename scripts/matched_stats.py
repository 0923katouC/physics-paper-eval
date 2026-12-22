"""Evaluation of the second test only. Frozen before 2025 targets are revealed."""
import argparse
from collections import Counter
from html import unescape
import json
from pathlib import Path
import numpy as np

from paper_eval.catalog import DATA, CLASS, file_hash, rows, write
from paper_eval.matched import PATH,OUT,PHYS,ASTRO,POOLS
from paper_eval.model import normalize,rank
from paper_eval.registration import registered
from scripts.match import freeze
from scripts.audit import crossref,day,TRACE
from scripts.evaluate import resample,wilson,ci,auc_one

PAIRS=(("JHEP","JCAP"),("PRL","PRD"),("ApJL","ApJ"),("A&A","MNRAS"))
ARMS=("score","topic","joint")


def inspect(work):
    key=list(rows(PATH/"outcomes.csv"))
    results=crossref(key,work)
    data=[]
    for r in key:
        u=results.get(r["doi"],{})
        f=work/"pdf"/(r["blind"]+".txt")
        marker=bool(TRACE.search(f.read_text().split("\f")[0])) if f.exists() else None
        if f.exists():
            digest=file_hash(f.with_suffix(".pdf"))
            assert digest==next(s["pdf_sha256"] for s in rows(PATH/"ratings.csv") if s["blind"]==r["blind"])
        data.append(dict(blind=r["blind"],issn="|".join(sorted(u.get("ISSN",[]))),
                         registered=registered(u.get("ISSN",[])) if u else "",
                         container=unescape(" | ".join(u.get("container-title",[]))),
                         kind=u.get("type",""),published=day(u,"published"),online=day(u,"published-online"),
                         page1="unknown" if marker is None else "yes" if marker else "no",
                         fetched=u.get("fetched_utc","")))
    write(PATH/"crossref.csv",data)


def merge():
    meta=json.loads((PATH/"draw.json").read_text())
    assert meta["key"]==file_hash(PATH/"outcomes.csv") and meta["cells"]==file_hash(PATH/"cells.csv")
    ratings={r["blind"]:r for r in rows(PATH/"ratings.csv")}
    preds={r["blind"]:r for r in json.loads((OUT/"predictions.json").read_text())}
    audit={r["blind"]:r for r in rows(PATH/"crossref.csv")} if (PATH/"crossref.csv").exists() else {}
    table=[]
    first=list(rows(DATA/"train.csv"))+list(rows(DATA/"outcomes.csv"))
    prior={r[k] for r in first for k in ("id","doi")}
    for r in rows(PATH/"outcomes.csv"):
        b=r["blind"]
        assert r["id"].startswith("25") and r["id"] not in prior and r["doi"] not in prior
        assert r["category"]==preds[b]["category"] and r["journal"] in POOLS[r["category"]]
        assert all(abs(sum(p.values())-1)<1e-10 and set(p)==set(POOLS[r["category"]]) for p in preds[b]["p"].values())
        item={**r,**ratings[b],**preds[b],**audit.get(b,{}),"stratum":r["category"]+"/"+r["journal"]}
        item["early"]=bool(item.get("online") and item["online"]>r["v1"] and
                           (not item.get("published") or item["published"]>r["v1"]) and
                           item.get("kind")=="journal-article" and item.get("registered")==item["journal"]
                           and item.get("page1")=="no" and not item["flag"])
        table.append(item)
    assert len(table)==len(preds)==len(ratings)==meta["n"]
    return table


def evaluate(a,tag,pair=None):
    n=len(a)
    weight=resample(a)
    out,delta=[],[]
    hits,loss={},{}
    for arm in ARMS:
        if pair:
            probs=[normalize({j:r["p"][arm][j] for j in pair}) for r in a]
        else:
            probs=[r["p"][arm] for r in a]
        target=[r["journal"] for r in a]
        ok=np.array([rank(p,1)[0]==j for p,j in zip(probs,target)],dtype=int)
        hits[arm]=ok
        ell=-np.log([max(1e-15,p[j]) for p,j in zip(probs,target)])
        loss[arm]=ell
        k=int(ok.sum())
        pred=[p[pair[0]] if pair else sum(v for j,v in p.items() if CLASS[j]=="B") for p in probs]
        y=[j==pair[0] if pair else CLASS[j]=="B" for j in target]
        denom=2 if pair else 4
        strong=[i for i,p in enumerate(probs) if max(p.values())>=.8]
        out.append(dict(sample=tag,arm=arm,n=n,k=denom,correct=k,accuracy=k/n,
                        lo=wilson(k,n)[0],hi=wilson(k,n)[1],chance=1/denom,
                        top3="" if pair else sum(j in rank(p) for p,j in zip(probs,target)),
                        logloss=ell.mean(),brier=np.mean([sum((p[t]-(j==t))**2 for t in p)
                                                        for p,j in zip(probs,target)]),
                        macro_recall=np.mean([ok[np.array(target)==t].mean() for t in sorted(set(target))]),
                        strong=len(strong),strong_ok=int(ok[strong].sum()),binary_auc=auc_one(y,pred),
                        binary_correct=sum((v>=.5)==t for v,t in zip(pred,y)),
                        binary_positive=sum(y)))
    for other in ("score","topic"):
        d=weight@(hits["joint"]-hits[other])/n
        e=weight@(loss["joint"]-loss[other])/n
        delta.append(dict(sample=tag,arm="joint",reference=other,n=n,delta_accuracy=d[0],
                          lo=ci(d[1:])[0],hi=ci(d[1:])[1],delta_logloss=e[0],
                          loss_lo=ci(e[1:])[0],loss_hi=ci(e[1:])[1]))
    return out,delta


def summarize():
    table=merge()
    a=[r for r in table if r["S"]]
    full=[r for r in table if r["S"] and not r["flag"]]
    early=[r for r in table if r["S"] and r["early"]]
    subs={"all":a,"unflagged":full,"early":early,"physics":[r for r in a if r["category"] in PHYS],
          "astronomy":[r for r in a if r["category"] in ASTRO]}
    for c in POOLS:
        subs[c]=[r for r in a if r["category"]==c]
    stats,contrasts=[],[]
    for k,v in subs.items():
        if v:
            s,d=evaluate(v,k)
            stats.extend(s)
            contrasts.extend(d)
    for pair in PAIRS:
        for suffix,subset in [("",a),("_early",early)]:
            v=[r for r in subset if r["journal"] in pair]
            if v:
                s,d=evaluate(v,"/".join(pair)+suffix,pair)
                stats.extend(s)
                contrasts.extend(d)
    write(OUT/"metrics.csv",stats)
    write(OUT/"contrasts.csv",contrasts)
    cases=[]
    for r in table:
        data={k:v for k,v in r.items() if k not in ("p","pdf_sha256","title_key")}
        for arm in ARMS:
            top=rank(r["p"][arm],1)[0]
            data[arm+"_top"]=top
            data[arm+"_prob"]=r["p"][arm][top]
            data[arm+"_p_true"]=r["p"][arm][r["journal"]]
        cases.append(data)
    write(OUT/"cases.csv",cases)
    details=[]
    for j in sorted(set(r["journal"] for r in a)):
        sub=[r for r in a if r["journal"]==j]
        for arm in ARMS:
            forecasts=Counter(rank(r["p"][arm],1)[0] for r in sub)
            for k in POOLS[sub[0]["category"]]:
                details.append(dict(journal=j,arm=arm,n=len(sub),predicted=k,count=forecasts[k]))
    write(OUT/"confusion.csv",details)
    print("Scored",len(a),"cleaned",len(early),"unflagged",len(full))
    print("Primary contrast",contrasts[0])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--audit",type=Path)
    a=p.parse_args()
    freeze(True)
    if a.audit:
        inspect(a.audit)
    summarize()

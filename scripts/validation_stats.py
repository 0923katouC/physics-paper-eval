"""Primary log-loss contrast on an untouched year, conditional on pre-specified candidates."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from html import unescape
import numpy as np

from paper_eval.catalog import DATA,CLASS,rows,write,file_hash
from paper_eval.matched import PHYS,POOLS,PATH
from paper_eval.model import normalize,rank
from paper_eval.registration import registered
from paper_eval.tempering import VALID,REPORT
from scripts.audit import crossref,TRACE,day
from scripts.evaluate import resample,wilson,ci,auc_one
from scripts.matched_stats import PAIRS
from scripts.validate import verify

ARMS=("score","topic","joint","calibrated")


def inspect(work):
    key=list(rows(VALID/"outcomes.csv"))
    cache=crossref(key,work)
    ratings={r["blind"]:r for r in rows(VALID/"ratings.csv")}
    data=[]
    for r in key:
        u=cache.get(r["doi"],{})
        b=r["blind"]
        txt=work/"pdf"/(b+".txt")
        mark="unknown"
        if txt.exists():
            pg=txt.read_text().split("\f")
            mark="yes" if TRACE.search(pg[0]) else "no"
            assert ratings[b]["pdf_sha256"]==file_hash(txt.with_suffix(".pdf"))
            if ratings[b]["S"]:
                assert all(pg[int(n)-1].strip() for n in ratings[b]["pages"].split(","))
        data.append(dict(blind=b,issn="|".join(sorted(u.get("ISSN",[]))),
                         registered=registered(u.get("ISSN",[])) if u else "",
                         container=unescape(" | ".join(u.get("container-title",[]))),
                         kind=u.get("type",""),published=day(u,"published"),online=day(u,"published-online"),
                         page1=mark,fetched=u.get("fetched_utc","")))
    write(VALID/"crossref.csv",data)


def merge():
    meta=json.loads((VALID/"draw.json").read_text())
    assert file_hash(VALID/"outcomes.csv")==meta["key"] and file_hash(VALID/"cells.csv")==meta["cells"]
    a=list(rows(VALID/"outcomes.csv"))
    old=[*rows(DATA/"train.csv"), *rows(DATA/"outcomes.csv"), *rows(PATH/"outcomes.csv")]
    for k in ("doi","id","blind"):
        assert len({r[k] for r in old+a})==len(old)+len(a)
    ratings={r["blind"]:r for r in rows(VALID/"ratings.csv")}
    pred={r["blind"]:r for r in json.loads((REPORT/"predictions.json").read_text())}
    cr={r["blind"]:r for r in rows(VALID/"crossref.csv")} if (VALID/"crossref.csv").exists() else {}
    assert len(pred)==len(ratings)==len(a)==meta["n"]
    for r in a:
        k=r["blind"]
        assert r["category"]==pred[k]["category"] and "2601"<=r["id"][:4]<="2606"
        assert all(abs(sum(p.values())-1)<1e-10 and set(p)==set(POOLS[r["category"]]) for p in pred[k]["p"].values())
        r.update({**ratings[k],**pred[k],**cr.get(k,{})})
        r["stratum"]=r["category"]+"/"+r["journal"]
        r["early"]=bool(r.get("online") and r["online"]>r["v1"] and not r["flag"] and
                        r["page1"]=="no" and r["kind"]=="journal-article" and r["registered"]==r["journal"]
                        and (not r["published"] or r["published"]>r["v1"]))
    return a


def evaluate(a,tag,pair=None):
    rs=resample(a)
    n=len(a)
    stats=[]
    delta=[]
    loss={}
    hits={}
    for arm in ARMS:
        preds=[r["p"][arm] if not pair else normalize({j:r["p"][arm][j] for j in pair}) for r in a]
        targets=[r["journal"] for r in a]
        loss[arm]=np.asarray([-np.log(max(1e-15,p[j])) for p,j in zip(preds,targets)])
        hits[arm]=np.asarray([int(rank(p,1)[0]==j) for p,j in zip(preds,targets)])
        h=int(hits[arm].sum())
        s=[i for i,p in enumerate(preds) if max(p.values())>=.8]
        v=[p[pair[0]] if pair else sum(t for j,t in p.items() if CLASS[j]=="B") for p in preds]
        y=[j==pair[0] if pair else CLASS[j]=="B" for j in targets]
        stats.append(dict(sample=tag,arm=arm,n=n,k=2 if pair else 4,correct=h,accuracy=h/n,
                          lo=wilson(h,n)[0],hi=wilson(h,n)[1],logloss=loss[arm].mean(),
                          brier=np.mean([sum((p[t]-(j==t))**2 for t in p) for p,j in zip(preds,targets)]),
                          top3="" if pair else sum(j in rank(p) for p,j in zip(preds,targets)),
                          mean_confidence=np.mean([max(p.values()) for p in preds]),
                          strong=len(s),strong_ok=int(hits[arm][s].sum()),
                          binary_auc=auc_one(y,v),binary_correct=sum((t>=.5)==u for t,u in zip(v,y))))
    for ref in ["joint","score","topic","uniform"]:
        scores=loss[ref] if ref!="uniform" else np.log(2 if pair else 4)
        correct=hits[ref] if ref!="uniform" else 1/(2 if pair else 4)
        v=rs@(loss["calibrated"]-scores)/n
        h=rs@(hits["calibrated"]-correct)/n
        delta.append(dict(sample=tag,reference=ref,n=n,delta_logloss=v[0],lo=ci(v[1:])[0],
                          hi=ci(v[1:])[1],delta_accuracy=h[0],acc_lo=ci(h[1:])[0],acc_hi=ci(h[1:])[1]))
    return stats,delta


def summarize():
    full=merge()
    a=[r for r in full if r["S"]]
    stats=[]
    differences=[]
    groups={"all":a,"early":[r for r in a if r["early"]],
            "unflagged":[r for r in a if not r["flag"]],
            "physics":[r for r in a if r["category"] in PHYS],
            "astronomy":[r for r in a if r["category"] not in PHYS]}
    for c in POOLS:
        groups[c]=[r for r in a if r["category"]==c]
    for name,items in groups.items():
        if items:
            s,d=evaluate(items,name)
            stats.extend(s)
            differences.extend(d)
    for pair in PAIRS:
        for name,items in [("",a),("_early",groups["early"])]:
            v=[r for r in items if r["journal"] in pair]
            if v:
                s,d=evaluate(v,"/".join(pair)+name,pair)
                stats.extend(s)
                differences.extend(d)
    write(REPORT/"metrics.csv",stats)
    write(REPORT/"contrasts.csv",differences)
    detailed=[]
    for r in full:
        rec={k:v for k,v in r.items() if k not in ("p","pdf_sha256","title_key")}
        for k,p in r["p"].items():
            top=rank(p,1)[0]
            rec[k+"_top"]=top
            rec[k+"_prob"]=p[top]
            rec[k+"_p_true"]=p[r["journal"]]
        detailed.append(rec)
    write(REPORT/"cases.csv",detailed)
    print("Scored",len(a),"strict",len(groups["early"]), "primary result",differences[0])


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--audit",type=Path)
    a=p.parse_args()
    verify()
    if a.audit:
        inspect(a.audit)
    summarize()

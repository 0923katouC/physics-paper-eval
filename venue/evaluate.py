"""Open the locked predictions and summarize paired accuracy, coverage and failure modes."""
from collections import Counter, defaultdict
import json
import math

import numpy as np

from levels.design import DATA as BASE
from levels.lock import q as old_q
from paired.draw import save
from paired.statistics import bootstrap, strat_auc, row_with_intervals, medians, wilson, spread
from paper_eval.catalog import CLASS, rows, write
from paper_eval.model import rank
from paper_eval.score import LEAVES
from venue import DATA, OUT
from venue.freeze import verify
from venue.model import BASELINE, PRIMARY, OTHERS, NAMES, raw
from venue.text import POOL, FIELDS, DESIGN

PLANNED={c:sum(DESIGN[c,j] for j in POOL[c]) for c in POOL}
SINGLE=("prior","v22","raw7","field","scores","topic","scope","combined")
CORE=("prior","v22","scores","topic","scope","combined")


def read():
    verify()
    trial=list(rows(BASE/"outcomes.csv"))
    assert len(trial)==480 and all(r["year"]=="2022" for r in trial)
    assert Counter((r["category"],r["journal"]) for r in trial)==DESIGN
    registry={r["blind"]:r for r in rows(BASE/"registration.csv")}
    predictions={r["blind"]:r for r in json.loads((OUT/"predictions.json").read_text())}
    review={r["blind"]:r for r in rows(DATA/"ratings.csv")}
    others={(r["blind"],r["arm"]):r for r in rows(BASE/"ratings.csv")}
    assert set(predictions)==set(r["blind"] for r in trial)
    if (DATA/"errata.csv").exists():
        for err in rows(DATA/"errata.csv"):
            assert review[err["blind"]]["evidence"]==err["before"]
            review[err["blind"]]["evidence"]=err["after"]
    cases=[]
    for t in trial:
        b=t["blind"]
        doc=review[b]
        expected=raw([int(doc[k]) for k in LEAVES])[0] if doc["S"] else None
        assert expected==predictions[b]["q"]
        cases.append(dict(t,doc=doc,others={a:others[b,a] for a in OTHERS},
                    registry=registry[b],strict=(not doc["flag"] and registry[b]["source_clean"]=="1"),
                    q=expected,models=predictions[b]["models"]))
    return cases


def vectors(data,name):
    y=np.array([r["position"]!="C" for r in data],dtype=int)
    p=np.array([r["models"][name]["p"] for r in data])
    v=[r["models"][name]["prob"] for r in data]
    journals=[r["journal"] for r in data]
    actual=np.array([u[j] for u,j in zip(v,journals,strict=True)])
    yhat=p>=.5
    t1=np.array([j in rank(u,1) for u,j in zip(v,journals,strict=True)])
    t3=np.array([j in rank(u,3) for u,j in zip(v,journals,strict=True)])
    bmult=np.array([sum((t-int(j==k))**2 for k,t in u.items()) for u,j in zip(v,journals,strict=True)])
    assert np.all((p>0)&(p<1)) and np.all(actual>0)
    x=dict(accuracy=(yhat==y).astype(float),loss=-np.log(np.where(y,p,1-p)),
           brier=(y-p)**2,top1=t1.astype(float),top3=t3.astype(float),venue_loss=-np.log(actual),
           venue_brier=bmult, sensitivity=yhat*y, specificity=(~yhat)*(1-y))
    x["within_side_loss"]=x["venue_loss"]-x["loss"]
    assert np.all(x["within_side_loss"]>=-1e-12)
    return y,p,x


def compare(data,methods,sample,field,store):
    if not data or len({r["position"]!="C" for r in data})<2:return
    n=len(data)
    cats=np.array([r["category"] for r in data])
    w=bootstrap([(r["category"],r["position"]!="C") for r in data])
    wf=w.astype(float)
    desc=dict(sample=sample,field=field,n=n)
    series={}
    hits={}
    for m in methods:
        y,p,x=vectors(data,m)
        pos=y==1
        sel=(p>=.8)|(p<=.2)
        total=int(sel.sum())
        right=int(x["accuracy"][sel].sum())
        precision=right/total if total else None
        lo,hi=wilson(right,total)
        hits[m]=x
        series[m]={k:wf@a/(sum(y) if k=="sensitivity" else n-sum(y) if k=="specificity" else n)
                   for k,a in x.items()}
        series[m]["within_auc"]=strat_auc(y,p,cats,PLANNED,w)
        series[m]["J_gap"]=100*(medians(p[pos],w[:,pos])-medians(p[~pos],w[:,~pos]))
        base=dict(desc,method=m,n_AB=int(sum(y)),correct=int(x["accuracy"].sum()),
                   first=int(x["top1"].sum()),three=int(x["top3"].sum()),
                   high_n=total,high_correct=right,high_precision=precision,high_lo=lo,high_hi=hi,
                   high_share=total/n,fallback=sum(r["models"][m]["used"]!=m for r in data))
        store["metrics"].append(row_with_intervals(base,series[m]))
    pairs=[(m,BASELINE) for m in methods if m!=BASELINE]
    pairs.extend([(PRIMARY,"prior"),(PRIMARY,"scores"),(PRIMARY,"topic"),(PRIMARY,"scope"),("scores","raw7"),
                  ("field",BASELINE),("ensemble",PRIMARY),(PRIMARY,"old"),("old","new")])
    for a,b in dict.fromkeys(pairs):
        if a not in methods or b not in methods:continue
        changed={}
        for k,prefix in (("accuracy","group"),("top1","venue")):
            d=hits[a][k]-hits[b][k]
            changed[prefix+"_gained"]=int((d==1).sum())
            changed[prefix+"_lost"]=int((d==-1).sum())
        base=dict(desc,method=a,reference=b,**changed)
        store["contrasts"].append(row_with_intervals(base,{k:series[a][k]-series[b][k] for k in series[a]}))


def fractions(data,store):
    for method in SINGLE:
        y,p,x=vectors(data,method)
        bins=np.minimum((p*10).astype(int),9)
        for i in range(10):
            idx=bins==i
            n=int(idx.sum())
            k=int(y[idx].sum())
            lo,hi=wilson(k,n)
            store["calibration"].append(dict(method=method,lower=i/10,upper=(i+1)/10,n=n,
                p_mean=p[idx].mean() if n else None,n_AB=k,observed=k/n if n else None,
                observed_lo=lo,observed_hi=hi))
        for cutoff in (.5,.6,.7,.8,.9):
            idx=(p>=cutoff)|(p<=1-cutoff+1e-12)
            n=int(idx.sum())
            k=int(x["accuracy"][idx].sum())
            lo,hi=wilson(k,n)
            store["selective"].append(dict(method=method,threshold=cutoff,n=len(y),answered=n,
                 coverage=n/len(y),correct=k,precision=k/n if n else None,lo=lo,hi=hi))


def paper(r):
    d=r["doc"]
    j=r["journal"]
    t={k:r[k] for k in ("blind","id","category","field","journal","position","doi")}
    t.update(v1_url="https://arxiv.org/pdf/"+r["id"]+"v1",
             doi_url="https://doi.org/"+r["registry"]["corrected_doi"],verified=r["registry"]["verified"],
             strict=int(r["strict"]),candidates=len(POOL[r["category"]]),q=r["q"],
             **{k:d[k] for k in ("task",*LEAVES,"flag","refs","pages","evidence")})
    for m in NAMES:
        v=r["models"][m]
        p,pr=v["p"],v["prob"]
        first=rank(pr,1)[0]
        t.update({m+"_p_AB":p,m+"_correct":int((p>=.5)==(CLASS[j]!="C")),
                  m+"_first":first,m+"_first_p":pr[first],m+"_actual_p":pr[j],
                  m+"_exact":int(first==j)})
    t["group_change"]=t["combined_correct"]-t["v22_correct"]
    t["venue_change"]=t["combined_exact"]-t["v22_exact"]
    t["recommendation"]=("abstain" if r["q"] is None else "AB" if t["combined_p_AB"]>=.8
                         else "C" if t["combined_p_AB"]<=.2 else "review")
    return t


def restart(cases,store):
    prefix=json.loads((DATA/"restart.json").read_text())
    fit=list(rows(BASE/"training.csv"))
    previous={(r["blind"],r["arm"]):r for r in rows(BASE/"ratings.csv")}
    for side,part in (("calibration",fit),("test",cases)):
        for a in OTHERS:
            stop=prefix[a]["rows"]
            for stage in ("previous","resumed"):
                work=[r for r in part if (int(previous[r["blind"],a]["order"])<=stop)==(stage=="previous")]
                entries=[r for r in work if previous[r["blind"],a]["S"]]
                qs=[old_q(previous[r["blind"],a]) for r in entries]
                n=len(entries)
                probs=[r["models"][a]["p"] for r in entries] if side=="test" else []
                truth=[int(r["position"]!="C") for r in entries]
                store["restart"].append(dict(sample=side,arm=a,stage=stage,n=len(work),
                    rated=n,n_AB=sum(truth),mean_q=np.mean(qs),median_q=np.median(qs),sd=np.std(qs,ddof=1),
                    correct=sum((p>=.5)==y for p,y in zip(probs,truth)) if probs else None,
                    loss=-np.mean([math.log(p if y else 1-p) for p,y in zip(probs,truth)]) if probs else None))


def descriptive(data,store):
    for field in ["全部",*dict.fromkeys(FIELDS.values())]:
        subset=[r for r in data if field=="全部" or r["field"]==field]
        for measure in ("q","J"):
            values=np.array([r["q"] if measure=="q" else 100*r["models"][PRIMARY]["p"] for r in subset])
            y=np.array([r["position"]!="C" for r in subset])
            w=bootstrap([(r["category"],r["position"]!="C") for r in subset])
            gap=medians(values[y],w[:,y])-medians(values[~y],w[:,~y])
            base=dict(field=field,measure=measure,n=len(subset),
                      median_AB=np.median(values[y]),median_C=np.median(values[~y]),**spread(values))
            store["separation"].append(row_with_intervals(base,{"gap":gap}))
    for j in sorted({r["journal"] for r in data}):
        part=[r for r in data if r["journal"]==j]
        entry=dict(journal=j,position=CLASS[j],n=len(part))
        for m in ("q","J"):
            x=[r["q"] if m=="q" else 100*r["models"][PRIMARY]["p"] for r in part]
            entry.update(dict(zip([m+"_p25",m+"_median",m+"_p75"],np.quantile(x,[.25,.5,.75]))))
        for name in CORE:
            y,p,t=vectors(part,name)
            entry[name+"_group_hits"]=int(sum(t["accuracy"]))
            entry[name+"_first_hits"]=int(sum(t["top1"]))
        store["journals"].append(entry)
    for c in sorted(POOL):
        part=[r for r in data if r["category"]==c]
        record=dict(category=c,field=FIELDS[c],n=len(part),choices=len(POOL[c]),candidates="|".join(POOL[c]))
        for name in CORE:
            _,_,x=vectors(part,name)
            record[name+"_group_hits"]=int(x["accuracy"].sum())
            record[name+"_first_hits"]=int(x["top1"].sum())
            record[name+"_venue_loss"]=float(x["venue_loss"].mean()) if part else None
        store["categories"].append(record)


def analyze():
    cases=read()
    rated=[r for r in cases if r["q"] is not None]
    shared=[r for r in rated if all(r["others"][a]["S"] for a in OTHERS)]
    strict=[r for r in rated if r["strict"]]
    store=defaultdict(list)
    store["papers"]=[paper(r) for r in cases]
    for name,sample,methods in [("rated",rated,SINGLE),("common",shared,NAMES),("all",cases,NAMES),
                                ("strict",strict,SINGLE)]:
        compare(sample,methods,name,"全部",store)
    for f in dict.fromkeys(FIELDS.values()):
        compare([r for r in rated if r["field"]==f],CORE,"field",f,store)
        compare([r for r in shared if r["field"]==f],("v22",*OTHERS,PRIMARY),"field_common",f,store)
    fractions(rated,store)
    descriptive(rated,store)
    restart(cases,store)
    x=next(t for t in store["contrasts"] if t["sample"]=="rated" and t["method"]==PRIMARY
           and t["reference"]==BASELINE)
    flags=dict(primary=bool(x["loss_hi"]<0 and x["within_auc_lo"]>-.03),
               auc=bool(x["within_auc_lo"]>0),accuracy=bool(x["accuracy_lo"]>0),
               venue_top1=bool(x["top1_lo"]>0),venue_probability=bool(x["venue_loss_hi"]<0))
    save(OUT/"criteria.json",dict(sample="rated",method=PRIMARY,reference=BASELINE,
              cuts=dict(loss_upper=0,auc_lower=-.03),passed=flags))
    for stem,lines in store.items():
        write(OUT/(stem+".csv"),lines)
    print("N rated, shared, strict",len(rated),len(shared),len(strict))
    print("Pre-specified criteria",flags)
    for t in store["metrics"]:
        if t["sample"]=="rated":
            print(t["method"],t["correct"],round(t["loss"],5),round(t["within_auc"],4),
                  t["first"],round(t["venue_loss"],5))


if __name__=="__main__":analyze()

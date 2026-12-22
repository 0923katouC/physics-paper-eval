"""Diagnostics of score compression and rating changes. No model selection."""
import argparse
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
from paired.draw import BATCHES,OUT,RESULTS,engines
from paired.statistics import spread,auc,bootstrap,interval
from paper_eval.catalog import rows,write
from paper_eval.score import LEAVES,RULES


def dense(x):
    z=spread(x)
    return dict(n=len(x),p10=z["p10"],p90=z["p90"],width80=z["p90"]-z["p10"],
                median=z["median"],minimum=min(x),maximum=max(x),
                low=z["dense_left"],high=z["dense_left"]+10,
                count=z["dense_count"],fraction=z["dense_share"])


def summary(scores):
    medians={k:np.median(v) for k,v in scores.items()}
    return {"papers":dense([q for s in scores.values() for q in s]),
            "journals":dense(list(medians.values())),
            "journals_n8":dense([m for k,m in medians.items() if len(scores[k])>=8])}


def previous():
    a=[r for r in rows(RESULTS/"all_papers.csv") if r["cohort"]=="test"]
    assert len(a)==323
    out=[]
    for key in ("q_old_weights","q"):
        scores=defaultdict(list)
        for r in a:scores[r["journal"]].append(float(r[key]))
        assert len(scores)==34
        for level,item in summary(scores).items():
            out.append(dict(arm=key,unit=level,**item))
    write(OUT/"previous_concentration.csv",out)
    x=np.asarray([float(r["q"])-float(r["q_old_weights"]) for r in a])
    w=[]
    for version in ("v1","v2"):
        raw=np.asarray([RULES[version][k] for k in LEAVES])
        w.append(raw/sum(raw))
    excess=sum(v for v in w[1]-w[0] if v>0)
    write(OUT/"previous_reweight.csv",[dict(n=len(a),mean=x.mean(),median_absolute=np.median(abs(x)),
                                      mae=np.mean(abs(x)),p90=np.quantile(abs(x),.9),
                                      maximum_observed=max(abs(x)),maximum_possible=100*excess)])
    assert max(abs(x))<=100*excess+1e-9


def current(root=OUT):
    totals=[]
    parts=[]
    distances=[]
    for engine in engines():
        allrows=list(rows(root/(engine+"_papers.csv")))
        a=[r for r in allrows if r["panel"]=="main" and r["split"]=="holdout"
           and all(r[k+"_q"] for k in BATCHES)]
        classes=np.array([r["position"] in ("A","B") for r in a])
        w=bootstrap([(r["category"],r["position"]!="C") for r in a])
        for arm in BATCHES:
            scores=defaultdict(list)
            for r in a:scores[r["journal"]].append(float(r[arm+"_q"]))
            for level,item in summary(scores).items():
                totals.append(dict(reader=engine,arm=arm,unit=level,**item))
            for k in (*LEAVES,"q"):
                score=np.array([float(r[arm+"_"+k]) for r in a])
                ys=auc(classes,score,w)
                a1,a2=interval(ys[1:])
                l,h=score[classes],score[~classes]
                parts.append(dict(reader=engine,arm=arm,item=k,n=len(a),
                                  mean_AB=l.mean(),mean_C=h.mean(),gap_mean=l.mean()-h.mean(),
                                  sd=score.std(ddof=1),median_AB=np.median(l),median_C=np.median(h),
                                  gap=np.median(l)-np.median(h),auc=ys[0],lo=a1,hi=a2,
                                  unique=len(set(score))))
        for base,arm in combinations(BATCHES,2):
            for k in (*LEAVES,"q"):
                x,y=[np.array([float(r[a0+"_"+k]) for r in a]) for a0 in (base,arm)]
                ok=(np.std(y)>0 and np.std(x)>0)
                dist=y-x
                distances.append(dict(reader=engine,arm=arm,reference=base,item=k,n=len(a),
                                  signed=dist.mean(),median_abs=np.median(abs(dist)),
                                  mean_abs=abs(dist).mean(),sd_change=dist.std(ddof=1),
                                  p90_abs=np.quantile(abs(dist),.9),
                                  r=np.corrcoef(x,y)[0,1] if ok else None,
                                  ties=sum(abs(dist)<1e-9)))
    write(root/"concentration.csv",totals)
    write(root/"components.csv",parts)
    write(root/"distances.csv",distances)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--previous-only",action="store_true")
    p.add_argument("--root",type=Path,default=OUT)
    args=p.parse_args()
    OUT.mkdir(exist_ok=True,parents=True)
    previous()
    if not args.previous_only:current(args.root)

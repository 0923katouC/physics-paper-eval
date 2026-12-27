"""Descriptive two-venue restrictions of frozen multi-venue probabilities."""
from itertools import combinations
import json

import numpy as np
from sklearn.metrics import roc_auc_score
from paper_eval.catalog import CLASS,rows,write
from paired.journals import FOCUS
from paired.statistics import bootstrap,row_with_intervals
from venue import OUT
from venue.freeze import verify
from venue.text import POOL

TARGETS=(*FOCUS,("PRD","JHEP"),("PRD","JCAP"),("JHEP","JCAP"),("ApJ","MNRAS"),("ApJ","A&A"),("A&A","MNRAS"))


def analyze():
    verify()
    docs=[r for r in rows(OUT/"papers.csv") if r["q"]]
    P={r["blind"]:r["models"] for r in json.loads((OUT/"predictions.json").read_text())}
    labels={j:{r["category"] for r in docs if r["journal"]==j} for j in sorted({r["journal"] for r in docs})}
    scores=[]
    delta=[]
    for a,b in combinations(labels,2):
        if (b,a) in TARGETS:a,b=b,a
        cats=sorted(labels[a]&labels[b])
        if not cats:continue
        subset=[r for r in docs if r["category"] in cats and r["journal"] in (a,b)]
        assert all(a in POOL[c] and b in POOL[c] for c in cats)
        y=np.array([r["journal"]==a for r in subset])
        n=len(y)
        group=np.array([r["category"] for r in subset])
        w=bootstrap([(r["category"],r["journal"]) for r in subset],5000 if (a,b) in TARGETS else 0).astype(float)
        header=dict(pair=a+"/"+b,categories=" ".join(cats),n=n,first_n=int(y.sum()),second_n=n-int(y.sum()),
                   smaller_than_8=int(min(y.sum(),n-y.sum())<8),same_group=int((CLASS[a]=="C")== (CLASS[b]=="C")))
        series={}
        hits={}
        for m in ("prior","v22","scope","combined"):
            probs=[P[r["blind"]][m]["prob"] for r in subset]
            p=np.array([pr[a]/(pr[a]+pr[b]) for pr in probs])
            # Keep original design priors; break ties using journal codes as in multiway prediction.
            pred=(p>.5)|((p==.5)&(a<b))
            hit=(pred==y).astype(int)
            truth=np.where(y,p,1-p)
            loss=-np.log(truth)
            weights=[]
            auc=[]
            for c in cats:
                ok=group==c
                weights.append(int(sum(ok&y))*int(sum(ok&~y)))
                auc.append(roc_auc_score(y[ok],np.round(p[ok],12)))
            base=dict(header,method=m,correct=int(hit.sum()),pairs=sum(weights),
                      category_pair_auc=np.average(auc,weights=weights))
            series[m]={"accuracy":w@hit/n,"loss":w@loss/n}
            hits[m]=hit
            scores.append(row_with_intervals(base,series[m]))
        change=hits["combined"]-hits["v22"]
        base=dict(header,method="combined",reference="v22",gained=int(sum(change==1)),lost=int(sum(change==-1)))
        delta.append(row_with_intervals(base,{k:v-series["v22"][k] for k,v in series["combined"].items()}))
    write(OUT/"conditional_pairs.csv",scores)
    write(OUT/"conditional_changes.csv",delta)
    print("Pairs with common primary categories",len(delta))


if __name__=="__main__":analyze()

"""Paired, category-matched comparisons for individual venues in the main panel.

The unit for a contrast is a pair of papers in the same primary category.
No publication label is used to choose or change a score.
"""
from collections import Counter
from itertools import combinations
import math
import numpy as np
from paired.draw import BATCHES, OUT, engines
from paired.statistics import bootstrap, interval, row_with_intervals
from paper_eval.catalog import CLASS, rows, write

FOCUS=(("PRL","PRD"),("PRL","JHEP"),("PRL","JCAP"),("PRL","PRB"),
       ("PRL","PRA"),("PRL","PRC"),("PRL","PRE"),("ApJL","ApJ"),
       ("ApJL","MNRAS"),("ApJL","A&A"),("PRX","PRL"))


def matched(sample,j,k,engine):
    primary=sorted({r["category"] for r in sample if r["journal"]==j}&
                   {r["category"] for r in sample if r["journal"]==k})
    if not primary:return [],[]
    a=[r for r in sample if r["journal"] in (j,k) and r["category"] in primary]
    y=np.asarray([r["journal"]==j for r in a])
    cats=np.asarray([r["category"] for r in a])
    w=bootstrap([(r["category"],r["journal"]) for r in a],5000 if (j,k) in FOCUS else 0)
    differences={}
    stats=[]
    desc=dict(reader=engine,pair=j+"/"+k,first_class=CLASS[j],second_class=CLASS[k],
              categories=" ".join(primary),n_first=int(y.sum()),n_second=int((~y).sum()),
              limited_support=int(min(y.sum(),(~y).sum())<8))
    for arm in BATCHES:
        x=np.asarray([float(r[arm+"_q"]) for r in a])
        pairs=0
        common=np.zeros(len(w))
        delta=np.zeros(len(w))
        for c in primary:
            v=np.flatnonzero((cats==c)&y)
            u=np.flatnonzero((cats==c)&~y)
            diff=x[v,None]-x[u]
            n=len(v)*len(u)
            weights=w[:,v,None]*w[:,None,u]
            assert np.all(weights.sum(axis=(1,2))==n)
            common+=np.sum(weights*((diff>0)+.5*(diff==0)),axis=(1,2))
            delta+=np.sum(weights*diff,axis=(1,2))
            pairs+=n
        agg=dict(auc=common/pairs,mean_gap=delta/pairs)
        differences[arm]=agg
        stats.append(row_with_intervals(dict(**desc,arm=arm,pairs=pairs,median_first=np.median(x[y]),
                                              median_second=np.median(x[~y])),agg))
    contrast=[]
    for base,arm in combinations(BATCHES,2):
        diff={k:z-differences[base][k] for k,z in differences[arm].items()}
        contrast.append(row_with_intervals(dict(**desc,arm=arm,reference=base),diff))
    return stats,contrast


def main(root=OUT):
    all_stats=[]
    all_differences=[]
    for engine in engines():
        a=[r for r in rows(root/(engine+"_papers.csv")) if r["panel"]=="main" and r["split"]=="holdout"
           and all(r[k+"_q"] for k in BATCHES)]
        js=sorted({r["journal"] for r in a},key=lambda k:(CLASS[k],k))
        for j,k in combinations(js,2):
            if (k,j) in FOCUS:j,k=k,j
            st,diff=matched(a,j,k,engine)
            all_stats+=st
            all_differences+=diff
    write(root/"journal_pairs.csv",all_stats)
    write(root/"journal_pair_deltas.csv",all_differences)
    print("Matched article-pair contrasts",len(all_stats))


if __name__=="__main__":main()

"""Diagnostic checks and exact contribution splits, computed only from released files."""
from __future__ import annotations
from itertools import combinations

import numpy as np
from scipy.stats import spearmanr
from paper_eval.catalog import rows,write
from paper_eval.score import RULES,LEAVES
from paired.draw import OUT,BATCHES,engines
from paired.statistics import bootstrap, interval
from paired.model import VARIANTS


def same_scores(row,a):
    return all(row[a+"_"+k]!="" for k in LEAVES)


def vector(entry,arm):
    return tuple(int(entry[arm+"_"+k]) for k in LEAVES)


def breakdown(study,reader,records):
    y=np.array([r["position"]!="C" for r in records])
    f=np.array([r["category"] for r in records])
    w=bootstrap(list(zip(f,y)))
    sign=w*(y/y.sum()-(1-y)/(~y).sum())[None,:]
    out=[]
    for arm in BATCHES:
        table=RULES[VARIANTS[arm][1]]
        weight=np.array([table[k] for k in LEAVES])
        weight=weight/weight.sum()
        points=np.array([vector(r,arm) for r in records])
        average=sign@points
        contribution=average*weight[None,:]
        q=np.array([float(r[arm+"_q"]) for r in records])
        np.testing.assert_allclose(points@weight,q,atol=1e-11)
        np.testing.assert_allclose(contribution.sum(axis=1),sign@q,atol=1e-11)
        for i,k in enumerate(LEAVES):
            lo,hi=interval(contribution[1:,i])
            out.append(dict(reader=reader,field=study,arm=arm,n=len(records),component=k,
                      normalized_weight=weight[i],mean_difference=average[0,i],points=contribution[0,i],
                      lo=lo,hi=hi,total_mean_gap=contribution[0].sum()))
    return out


def agreement(records_a,records_b,a,b,label):
    t1={r["id"]:r for r in records_a if same_scores(r,a)}
    t2={r["id"]:r for r in records_b if same_scores(r,b)}
    ids=sorted(set(t1)&set(t2))
    u=np.array([float(t1[i][a+"_q"]) for i in ids])
    v=np.array([float(t2[i][b+"_q"]) for i in ids])
    diff=v-u
    t=sum(vector(t1[i],a)==vector(t2[i],b) for i in ids)
    text=sum(t1[i][a+"_evidence"]==t2[i][b+"_evidence"] for i in ids)
    decisions=np.mean([(float(t1[i][a+"_p_AB"])>=.5)==(float(t2[i][b+"_p_AB"])>=.5) for i in ids])
    return dict(sample=label,first=a,second=b,n=len(ids),mean_change=np.mean(diff),
                median_absolute=np.median(abs(diff)),p90_absolute=np.quantile(abs(diff),.9),
                above_five=sum(abs(diff)>=5),spearman=spearmanr(u,v).statistic,
                match_vector=t,match_note=text,decision_agreement=decisions)


def summarize(out=OUT):
    sources=engines()
    book={e:[r for r in rows(out/(e+"_papers.csv")) if r["split"]=="holdout" and r["panel"]=="main"]
          for e in sources}
    checks=[]
    contributions=[]
    for reader,records in book.items():
        shared=[r for r in records if all(same_scores(r,a) for a in BATCHES)]
        for group in ["全部",*sorted({r["field"] for r in records})]:
            selected=shared if group=="全部" else [r for r in shared if r["field"]==group]
            if len({r["position"]!="C" for r in selected})<2:continue
            contributions.extend(breakdown(group,reader,selected))
        for a,b in combinations(BATCHES,2):
            checks.append(agreement(records,records,a,b,reader))
    if len(book)>1:
        for a in BATCHES:checks.append(agreement(*book.values(),a,a,"same_variant"))
    write(out/"gap_contributions.csv",contributions)
    write(out/"agreement.csv",checks)
    print("Verified contribution sums in",len(contributions),"rows and",len(checks),"paired rating checks")


if __name__=="__main__":summarize()

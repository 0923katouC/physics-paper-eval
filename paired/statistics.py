"""Paired stratified bootstrap for the matched time holdout.

Every pair of algorithms gets the same article weight on each draw. This
conditions on the original calibration cohort and on the observed readers.
"""
from collections import Counter
from math import sqrt
import numpy as np

B=5000
SEED=20261222


def bootstrap(strata,replicates=B):
    """The first row is always the observed sample."""
    positions={}
    for i,s in enumerate(strata):
        positions.setdefault(s,[]).append(i)
    out=np.ones((replicates+1,len(strata)),dtype=np.int16)
    rng=np.random.default_rng(SEED)
    for s,ix in sorted(positions.items()):
        out[1:,ix]=rng.multinomial(len(ix),np.full(len(ix),1/len(ix)),size=replicates)
    return out


def interval(a):
    x=np.asarray(a,dtype=float)
    x=x[np.isfinite(x)]
    if not len(x):return None,None
    return tuple(float(s) for s in np.quantile(x,[.025,.975]))


def wilson(k,n):
    if n==0: return (None,None)
    z=1.959963984540054
    p=k/n
    den=1+z*z/n
    mid=(p+z*z/(2*n))/den
    half=z*sqrt(p*(1-p)/n+.25*z*z/(n*n))/den
    return max(0,mid-half),min(1,mid+half)


def auc(y,x,w):
    """Weighted Mann-Whitney statistic. Ties get half credit."""
    y=np.asarray(y,bool)
    x=np.asarray(x)
    if len(y)==0 or np.all(y) or not np.any(y):
        return np.full(len(w),np.nan)
    _,ix=np.unique(x,return_inverse=True)
    pos=np.zeros((len(w),ix.max()+1),dtype=np.int32)
    neg=np.zeros_like(pos)
    for i,k in enumerate(ix):
        (pos if y[i] else neg)[:,k]+=w[:,i]
    d=pos.sum(1)*neg.sum(1)
    s=np.sum(pos*(np.cumsum(neg,axis=1)-.5*neg),axis=1)
    return np.divide(s,d,where=d>0,out=np.full(len(d),np.nan))


def strat_auc(y,x,cats,quota,w):
    """Weight each within-category AUC by its original planned sample size."""
    num,den=0.0,0
    for cat in np.unique(cats):
        ix=np.where(cats==cat)[0]
        if not np.any(y[ix]) or np.all(y[ix]):continue
        num+=quota[cat]*auc(y[ix],x[ix],w[:,ix])
        den+=quota[cat]
    return num/den if den else np.full(len(w),np.nan)


def medians(x,w):
    """Vectorized order statistics for integer bootstrap counts."""
    order=np.argsort(x)
    n=len(x)
    cdf=np.cumsum(w[:,order],axis=1,dtype=np.int32)
    if not np.all(cdf[:,-1]==n):raise ValueError("Group count must stay constant")
    lo=np.argmax(cdf>(n-1)//2,axis=1)
    hi=np.argmax(cdf>n//2,axis=1)
    return (x[order[lo]]+x[order[hi]])/2


def spread(q):
    a=np.sort(np.round(np.asarray(q,dtype=float),9))
    counts=np.searchsorted(a,np.round(a+10,9),side="left")-np.arange(len(a))
    i=int(np.argmax(counts))
    return dict(dense_left=a[i],dense_count=int(counts[i]),dense_share=counts[i]/len(a),
                in75_85=int(((a>=75)&(a<85)).sum()),p10=np.quantile(a,.1),p90=np.quantile(a,.9),
                median=np.median(a),sd=np.std(a,ddof=1) if len(a)>1 else None)


def row_with_intervals(base,series):
    result=base.copy()
    for k,arr in series.items():
        result[k]=float(arr[0]) if np.isfinite(arr[0]) else None
        result[k+"_lo"],result[k+"_hi"]=interval(arr[1:])
    return result


def discrimination(y,x,cat,quota,w):
    if len(set(y))<2:raise ValueError("Both groups needed")
    pos=x[y]
    neg=x[~y]
    pooled=sqrt(((pos-pos.mean())@(pos-pos.mean())+(neg-neg.mean())@(neg-neg.mean()))/max(len(x)-2,1))
    basic=dict(positive=len(pos),median_AB=np.median(pos),median_C=np.median(neg),
               mean_gap=pos.mean()-neg.mean(),
               standardized_gap=(pos.mean()-neg.mean())/pooled if pooled>0 else None,
               **spread(x))
    arr=dict(gap=medians(pos,w[:,y])-medians(neg,w[:,~y]),
             auc=auc(y,x,w),within_auc=strat_auc(y,x,cat,quota,w))
    return basic,arr


def binary(y,p,w):
    calls=p>=.5
    hits=calls==y
    k=int(hits.sum())
    high=(p>=.8)|(p<=.2)
    n=len(p)
    ll=-np.log(np.clip(np.where(y,p,1-p),1e-15,1))
    basic=dict(correct=k,balanced=(hits[y].mean()+hits[~y].mean())/2,
               high_n=int(high.sum()),high_correct=int(hits[high].sum()),
               tp=int((y&calls).sum()),tn=int((~y&~calls).sum()),
               fp=int((~y&calls).sum()),fn=int((y&~calls).sum()),
               predicted=p.mean(),observed=y.mean())
    a=dict(accuracy=w@hits.astype(float)/n,loss=w@ll/n,brier=w@((p-y)**2)/n)
    return basic,a


def comparisons(rows,labels,quota,vers,*,replicates=B,raw=True):
    y=np.asarray([r["position"] in ("A","B") for r in rows])
    cats=np.asarray([r["category"] for r in rows])
    w=bootstrap(list(zip(cats,y)),replicates)
    out,delta,series,correct=[],[],{},{}
    for arm in vers:
        name=arm.removesuffix("_learned")
        key="learned" if arm.endswith("_learned") else "p"
        z=[r["models"][name] for r in rows]
        p=np.asarray([t[key] for t in z])
        top=[sorted(t["prob"],key=lambda k:(-t["prob"][k],k)) for t in z]
        d,s=binary(y,p,w)
        correct[arm]=(p>=.5)==y
        if raw:
            x=p*100 if key=="learned" else np.asarray([v["q"] for v in z])
            b,a=discrimination(y,x,cats,quota,w)
            d.update(b)
            s.update(a)
        series[arm]=s
        rec=row_with_intervals(dict(**labels,arm=arm,n=len(y),**d),s)
        rec["accuracy_lo"],rec["accuracy_hi"]=wilson(d["correct"],len(y))
        rec["top1"]=sum(r["journal"]==z[0] for r,z in zip(rows,top)) if key=="p" else None
        rec["top3"]=sum(r["journal"] in z[:3] for r,z in zip(rows,top)) if key=="p" else None
        out.append(rec)
    for i,arm in enumerate(vers):
        for ref in vers[:i]:
            diff={k:v-series[ref][k] for k,v in series[arm].items()}
            desc=dict(**labels,arm=arm,reference=ref,n=len(y),
                      gains=int((correct[arm]&~correct[ref]).sum()),losses=int((~correct[arm]&correct[ref]).sum()))
            delta.append(row_with_intervals(desc,diff))
    return out,delta,series


def within_effects(arms,labels):
    """Average the two possible paths through the 2 x 2 rating/weight table."""
    old=arms["old"]
    new=arms["new"]
    old_swapped=arms["old_rescored"]
    new_swapped=arms["new_rescored"]
    out=[]
    for k in old:
        total=new[k]-old[k]
        weight=.5*((old_swapped[k]-old[k])+(new[k]-new_swapped[k]))
        rating=.5*((new_swapped[k]-old[k])+(new[k]-old_swapped[k]))
        np.testing.assert_allclose(total,weight+rating,atol=1e-10)
        out.append(row_with_intervals(dict(**labels,metric=k),dict(total=total,weight=weight,rating=rating)))
    return out

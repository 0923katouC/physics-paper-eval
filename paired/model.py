"""Frozen probability family for balanced-category blind review. No article lookup."""
from collections import Counter, defaultdict
from math import exp, fsum
from statistics import mean
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from paper_eval.catalog import CLASS
from paper_eval.score import LEAVES, panel
from paired.draw import SAME

VARIANTS = {
    "old":("old","v1"),
    "new":("new","v2"),
    "anchor":("anchor","v1"),
    "old_rescored":("old","v2"),
    "new_rescored":("new","v1"),
    "anchor_rescored":("anchor","v2"),
}
THREES = {tuple(v) for v in SAME.values()}


def by(records,keys):
    out=defaultdict(list)
    for r in records:
        out[tuple(r[k] for k in keys)].append(r)
    return out


def values(r):
    if not r.get("S"):
        return None
    v={k:int(r[k]) for k in LEAVES}
    if any(not 0<=x<=100 for x in v.values()):
        raise ValueError("Outside 0..100")
    return v


def score(items,version):
    return panel(items,version) if items is not None else None


def logistic(x,y,strength=1.0):
    """Nonnegative slopes, unpenalized intercept, penalty is on the summed loss."""
    x=np.asarray(x,dtype=float)
    if x.ndim==1:
        x=x[:,None]
    y=np.asarray(y,dtype=float)
    assert len(x)==len(y) and len(np.unique(y))==2
    mu=x.mean(axis=0)
    sd=x.std(axis=0)
    sd=np.where(sd>1e-12,sd,1.0)
    z=(x-mu)/sd
    def objective(v):
        a=v[0]+z@v[1:]
        loss=np.sum(np.logaddexp(0,a)-a*y)+strength*(v[1:]@v[1:])/2
        err=expit(a)-y
        return loss,np.r_[err.sum(),z.T@err+strength*v[1:]]
    ans=minimize(objective,np.zeros(1+x.shape[1]),jac=True,method="L-BFGS-B",
                 bounds=[(None,None)]+[(0,None)]*x.shape[1],
                 options=dict(ftol=1e-14,gtol=1e-9,maxiter=500))
    if not ans.success:
        raise ValueError(ans.message)
    return dict(center=mu.tolist(),scale=sd.tolist(),intercept=float(ans.x[0]),
                coef=ans.x[1:].tolist(),penalty=strength,n=len(y))


def chance(model,x):
    if x is None: return 0.5
    if isinstance(x,(float,int)):x=[x]
    z=model['intercept']+fsum((v-u)*w/s for v,u,w,s in zip(x,model['center'],model['coef'],model['scale'],strict=True))
    return float(expit(z))


def softmax(logits):
    top=max(logits.values())
    u={k:exp(v-top) for k,v in logits.items()}
    return {k:v/fsum(u.values()) for k,v in u.items()}


def scope_fit(records):
    answer={}
    for js in sorted(THREES):
        rows=[r for r in records if tuple(SAME[r["category"]])==js and r["q"] is not None]
        by_journal={j:[r["q"] for r in rows if r["journal"]==j] for j in js}
        means={j:mean(s) for j,s in by_journal.items() if s}
        center=mean(r["q"] for r in rows)
        pooled=fsum((v-means[k])**2 for k,s in by_journal.items() for v in s)/(len(rows)-len(means))
        result=dict(variance=max(pooled,1e-8),means={k:(fsum(s)+6*center)/(len(s)+6) for k,s in by_journal.items()},
                    counts={k:len(s) for k,s in by_journal.items()})
        for c,options in SAME.items():
            if options==js:answer[c]=result
    return answer


def scope_probs(model,cat,q):
    m=model[cat]
    if q is None:return dict.fromkeys(SAME[cat],1/3)
    return softmax({j:-(q-m["means"][j])**2/(2*m["variance"]) for j in SAME[cat]})


def journal_given_category(records):
    """Use the design frequency within each side to rank the exact venue."""
    out=defaultdict(Counter)
    for r in records:
        out[r["category"]][r["journal"]]+=1
    priors={}
    for c,count in sorted(out.items()):
        den=Counter()
        for j,n in count.items():den[CLASS[j]!="C"]+=n
        assert den[True]==den[False]>0
        priors[c]={j:n/den[CLASS[j]!="C"] for j,n in sorted(count.items())}
    return priors


def journal_probs(model,category,p):
    return {j:prob*(p if CLASS[j]!="C" else 1-p)
            for j,prob in model["journal_given_category"][category].items()}


def fit_one(records):
    assert all(r["year"]=="2020" and r["split"]=="fit" for r in records)
    main=[r for r in records if r["panel"]=="main"]
    scope=[r for r in records if r["panel"]=="scope"]
    kept=[r for r in main if r["q"] is not None]
    if len(kept)<2:raise ValueError("Insufficient calibration observations")
    y=[int(r["position"]!="C") for r in kept]
    return dict(
        score=logistic([r["q"] for r in kept],y),
        slope=logistic([[r["items"][k] for k in LEAVES] for r in kept],y,8),
        scope=scope_fit(scope),journal_given_category=journal_given_category(main),
        reference=sorted(r["q"] for r in kept),
    )


def inputs(record,version):
    x=values(record)
    return dict(items=x,q=score(x,version))


def predict_one(r,t,model):
    q=t["q"]
    if r["panel"]=="scope":
        return dict(q=q,prob=scope_probs(model["scope"],r["category"],q))
    j=chance(model["score"],q)
    learned=chance(model["slope"],[t["items"][k] for k in LEAVES] if t["items"] else None)
    return dict(q=q,p=j,learned=learned,prob=journal_probs(model,r["category"],j))


def train_predict(records,train,queries):
    assert len(train)==312 and len(queries)==624
    assert not {r["blind"] for r in train} & {r["blind"] for r in queries}
    assert all(set(r)=={"blind","category","panel","field","long_form"} for r in queries)
    ratings={(r["arm"],r["code"]):r for r in records}
    assert len(ratings)==len(records)==2880
    models={}
    pred={r["blind"]:dict(blind=r["blind"],models={}) for r in queries}
    for variant,(arm,version) in VARIANTS.items():
        cal=[dict(r,**inputs(ratings[arm,r["blind"]],version)) for r in train]
        models[variant]=fit_one(cal)
        for r in queries:
            b=r["blind"]
            entry=predict_one(r,inputs(ratings[arm,b],version),models[variant])
            if r["long_form"]=="1" and variant==arm:
                entry["long"]=predict_one(r,inputs(ratings[arm,b+"-long"],version),models[variant])
            pred[b]["models"][variant]=entry
    return models,list(pred.values())

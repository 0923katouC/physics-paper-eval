"""A venue forecast is downstream of the scientific judgment. It cannot change q."""
import math

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp

from paired.model import logistic, chance, journal_given_category, softmax
from paper_eval.catalog import CLASS
from paper_eval.score import LEAVES, panel
from venue.text import FIELDS, POOL, side_logit

BASELINE="v22"
PRIMARY="combined"
OTHERS=("old","new","level")
BATCH=(BASELINE,*OTHERS)
NAMES=("prior",*BATCH,"raw7","field","scores","topic","scope","combined","ensemble")
NORM_MASS=20
PENALTY=8.
WITHIN_PENALTY=4.
EXTENDED=("topic","combined","ensemble")


def raw(items):
    if items is None:
        return None
    if len(items)!=len(LEAVES) or any(type(v) not in (int,float) or not 0<=v<=100 for v in items):
        raise ValueError("Expected seven scores in [0, 100]")
    return [panel(dict(zip(LEAVES,items,strict=True)),"v1"), *items]


def reference(records):
    """Shrink first and second field moments to common calibration moments."""
    x=np.asarray([raw(r["items"]) for r in records],dtype=float)
    mu=x.mean(axis=0)
    second=(x*x).mean(axis=0)
    params={}
    for field in sorted(set(FIELDS.values())):
        sel=np.array([r["field"]==field for r in records])
        z=x[sel]
        den=len(z)+NORM_MASS
        u=(z.sum(axis=0)+NORM_MASS*mu)/den
        var=((z*z).sum(axis=0)+NORM_MASS*second)/den-u*u
        params[field]=dict(center=u.tolist(),scale=np.sqrt(np.maximum(var,1e-8)).tolist(),n=len(z))
    return dict(fields=params, global_center=mu.tolist(),global_scale=x.std(axis=0).tolist(),
                reference=sorted(x[:,0].tolist()), n=len(x), pool=NORM_MASS)


def normalize(x, norms, field):
    f=norms["fields"][field]
    return [(v-u)/s for v,u,s in zip(x,f["center"],f["scale"],strict=True)]


def info(adv, category, shares):
    if adv is None:
        return None
    if set(adv["journal_logits"])!=set(POOL[category]):
        raise ValueError("Category-specific text evidence required")
    if adv["global_hits"]<20 or adv["local_hits"]<5:
        return None
    return [adv["global_logit"],side_logit(adv,shares)]


def features(r, model):
    c=r["category"]
    field=FIELDS[c]
    if r.get("field",field)!=field:
        raise ValueError("Unexpected field for category")
    v=raw(r["items"])
    evidence=info(r.get("signals"),c,model["shares"][c])
    z=normalize(v,model["norms"],field) if v is not None else None
    other=[r.get("other",{}).get(a) for a in OTHERS]
    return dict(v22=v[:1] if v else None,
                raw7=v[1:] if v else None,
                field=z[:1] if z else None, scores=z,
                topic=evidence,
                combined=z+evidence if z and evidence else None,
                ensemble=z[:1]+other+evidence if z and evidence and None not in other else None,
                **{k:([t] if t is not None else None) for k,t in zip(OTHERS,other,strict=True)})


def within_fit(records,shares):
    # Conditional likelihood given the actual side, so a side error is never counted twice.
    sets=[]
    for r in records:
        c,j = r["category"],r["journal"]
        if info(r["signals"],c,shares[c]) is None:
            continue
        same=[name for name in POOL[c] if (CLASS[name]=="C")== (CLASS[j]=="C")]
        if len(same)<2:
            continue
        logfreq=np.log([shares[c][name] for name in same])
        evidence=np.array([r["signals"]["journal_logits"][name] for name in same])
        sets.append((logfreq,evidence,same.index(j)))
    def objective(t):
        loss=0.
        for base,lx,i in sets:
            x=base+t*lx
            loss+=logsumexp(x)-x[i]
        return loss+WITHIN_PENALTY*t*t/2
    res=minimize_scalar(objective,bounds=(0,4),method="bounded",options=dict(xatol=1e-11))
    if not res.success:
        raise ArithmeticError(res.message)
    return dict(weight=0. if objective(0.)<=res.fun else float(res.x),
                n=len(sets),penalty=WITHIN_PENALTY)


def fit(train):
    if len(train)!=240 or any(r["year"]!="2020" or r["split"]!="fit" for r in train):
        raise ValueError("Only the 240 balanced 2020 calibration papers are allowed")
    if len(set(r["blind"] for r in train))!=240:
        raise ValueError("Duplicate calibration article")
    scored=[r for r in train if r["items"] is not None]
    model=dict(shares=journal_given_category(train),norms=reference(scored),fits={})
    model["scope"]=within_fit(scored,model["shares"])
    feat=[(features(r,model),int(r["position"]!="C")) for r in train]
    for arm in NAMES[1:]:
        if arm=="scope":continue  # A planned decomposition, not a separately fitted binary model.
        xy=[(v[arm],y) for v,y in feat if v[arm] is not None]
        x,y=zip(*xy)
        strength=1. if arm in BATCH or arm=="field" else PENALTY
        model["fits"][arm]=logistic(x,y,strength)
    return model


def distribute(p,shares,signals=None,weight=0.):
    result={}
    for high,prob in ((True,p),(False,1-p)):
        logits={j:math.log(f)+(weight*signals["journal_logits"][j] if signals else 0.)
                for j,f in shares.items() if (CLASS[j]!="C")==high}
        result.update({j:prob*t for j,t in softmax(logits).items()})
    assert abs(math.fsum(result.values())-1)<1e-10
    return result


def predict(query,model):
    if set(query)&{"journal","doi","id","position","label","online","title","authors","year"}:
        raise ValueError("Do not supply target identifiers or journal labels")
    fields=features(query,model)
    c=query["category"]
    shares=model["shares"][c]
    results={}
    for arm in NAMES:
        if arm=="scope":
            # Only the distribution of probability *within* a side changes.
            p=results[BASELINE]["p"]
            ok=fields["topic"] is not None and fields[BASELINE] is not None
            text=query["signals"] if ok else None
            results[arm]=dict(p=p,prob=distribute(p,shares,text,model["scope"]["weight"]),
                              used=arm if ok else results[BASELINE]["used"])
            continue
        eff=arm
        if eff=="ensemble" and fields[eff] is None:eff=PRIMARY
        if eff==PRIMARY and fields[eff] is None:eff="scores"
        if eff!="prior" and fields[eff] is None:eff="prior"
        p=.5 if eff=="prior" else chance(model["fits"][eff],fields[eff])
        text=query["signals"] if eff in EXTENDED else None
        vector=distribute(p,shares,text,model["scope"]["weight"])
        results[arm]=dict(p=p, prob=vector, used=eff)
    return dict(q=fields["v22"][0] if fields["v22"] else None, models=results)


def components(r,model,method=PRIMARY):
    """Additive log odds relative to the calibration means. No causal interpretation."""
    aligned=[k for k in ("q",*LEAVES,"joint","local")]
    if method=="scores": aligned=aligned[:-2]
    if method=="v22": aligned=aligned[:1]
    if method not in ("combined","scores","v22"):
        raise ValueError("Choose a one-reader forecast with a recorded score")
    x=features(r,model)[method]
    fit=model["fits"][method]
    return dict(intercept=fit["intercept"],**{
        name:(v-u)*a/s for name,v,u,s,a in zip(aligned,x,fit["center"],
                                               fit["scale"],fit["coef"],strict=True)})

"""Small, transparent published-venue models. Fitting requires only the standard library."""
from collections import Counter, defaultdict
from math import exp, fsum, log
import statistics as stats

from .catalog import CLASS, JOURNALS, field
from .score import LEAVES, panel

VENUES = JOURNALS + ["OTHER"]
ARMS = ("base", "field", "score", "old_raw", "old_norm", "raw", "norm", "learned")
KNOWN = ("A", "B", "C")
PAIRS = (("PRL","PRD"), ("ApJL","ApJ"), ("PRL","PRB"), ("JHEP","JCAP"),
         ("PRD","JHEP"), ("PRD","JCAP"), ("ApJ","MNRAS"), ("PRX","PRL"))
BLOCKS = [
    (("Astro", "GR", "HEP"), ("PRD", "JHEP", "JCAP")),
    (("Matter", "Quantum"), ("PRL", "PRX", "NatPhys"))
]


def add_scores(r):
    v = {k: int(r[k]) for k in LEAVES}
    return dict(r, q1=panel(v,"v1"), q2=panel(v))


def shifts(train, old=False):
    """Compare medians within the same journal. No test label is used."""
    q = "q1" if old else "q2"
    cells = defaultdict(list)
    for r in train:
        cells[r["journal"],r["field"]].append(r[q])
    answer = {}
    for fields, journals in BLOCKS:
        if not old and "HEP" in fields:
            journals = journals + ("PRL",)
        support = [j for j in journals if all(len(cells[j,f]) >= 4 for f in fields)]
        for f in fields:
            d = {}
            for j in support:
                med = {g: stats.median(cells[j,g]) for g in fields}
                d[j] = med[f] - stats.mean(med.values())
            n = sum(len(cells[j,f]) for j in support)
            usable = len(support)>=3
            consensus = max(sum(v*s>0 for v in d.values()) for s in (-1,1))
            if old:
                delta = stats.mean(d.values()) * n / (n+20) if usable else 0.0
                bound = 3
            else:
                delta = stats.median(d.values()) * n / (n+30) if usable and consensus>=3 else 0.0
                bound = 2
            answer[f] = dict(offset=max(-bound,min(bound,delta)), by_journal=d, n=n, usable=usable,
                             consensus=consensus)
    return answer


def adjusted(q, f, offsets):
    return min(100.0, max(0.0, q - offsets.get(f, {}).get("offset", 0.0)))


def distribution(counts, prior, strength):
    denom = sum(counts.values())+strength
    return {j:(counts.get(j,0)+strength*p)/denom for j,p in prior.items()}


def priors(records, population=False):
    total, groups, subs = Counter(), defaultdict(Counter), defaultdict(Counter)
    for r in records:
        if population and int(r["year"]) > 2022:
            continue
        n = int(r.get("n",1))
        j, g, c = r["journal"], r["field"], r["category"]
        total[j] += n
        groups[g][j] += n
        subs[c][j] += n
    cats = VENUES if population else JOURNALS
    if not total or set(total)-set(cats):
        raise ValueError("unexpected data frame")
    prior = distribution(total,{j:1/len(cats) for j in cats},len(cats)/2)
    gprobs = {g:distribution(groups[g],prior,8) for g in sorted(groups)}
    cprobs = {c:distribution(subs[c],gprobs[field(c)],4) for c in sorted(subs)}
    return dict(base=prior, by_field=gprobs, by_category=cprobs)


def likelihood(train, q, offsets):
    by = defaultdict(list)
    for r in train:
        by[CLASS[r["journal"]]].append(adjusted(r[q],r["field"],offsets))
    means = {k:stats.mean(by[k]) for k in KNOWN}
    variance = sum((x-means[k])**2 for k in KNOWN for x in by[k])/(len(train)-3)
    return dict(means=means, variance=max(4,variance), offsets=offsets,
                span=[min(x for v in by.values() for x in v),max(x for v in by.values() for x in v)])


def discriminant(train):
    """Nonnegative logistic slopes with ridge penalty and leave-one-out prior.

    The target is a venue contrast, never an estimate of a paper's merit.
    """
    x, y, z = [], [], []
    for n, r in enumerate(train):
        past = train[:n]+train[n+1:]
        probs = priors(past)
        cat, g = r["category"], r["field"]
        p = probs["by_category"].get(cat,probs["by_field"].get(g,probs["base"]))
        pc = class_prob(p)["C"]
        z.append(log((1-pc)/pc))
        x.append([1.0]+[(float(r[k])-80)/10 for k in LEAVES])
        y.append(int(CLASS[r["journal"]]!="C"))
    lam = 8
    coefs = [0.0]*len(x[0])
    # Coordinate descent using a global upper bound on each second derivative.
    for _ in range(2000):
        largest = 0
        for j in range(len(coefs)):
            l2 = lam if j else 0.0
            grad = fsum(((1/(1+exp(-t)))-label)*v[j] for v,t,label in zip(x,z,y))+l2*coefs[j]
            bound = 0.25*fsum(v[j]**2 for v in x)+l2
            new = coefs[j]-grad/bound
            if j:
                new = max(0,new)
            step = new-coefs[j]
            largest = max(largest,abs(step))
            z = [t+step*v[j] for t,v in zip(z,x)]
            coefs[j] = new
        if largest<1e-10:
            break
    else:
        raise ArithmeticError("logistic fit failed to converge")
    return dict(intercept=coefs[0], slopes=dict(zip(LEAVES,coefs[1:])), penalty=lam)


def fit(train, frame):
    if any(r["split"]!="train" or int(r["year"]) not in (2021,2022) for r in train):
        raise ValueError("only designated training data allowed")
    train = [add_scores(r) for r in train if r.get("S")]
    normal = shifts(train)
    old = shifts(train,True)
    ll = dict(raw=likelihood(train,"q2",{}), norm=likelihood(train,"q2",normal),
              old_raw=likelihood(train,"q1",{}), old_norm=likelihood(train,"q1",old))
    pairs = {}
    for a,b in PAIRS:
        x = {j:[adjusted(r["q2"],r["field"],normal) for r in train if r["journal"]==j] for j in (a,b)}
        if min(map(len,x.values()))<4:
            continue
        means = {j:stats.mean(v) for j,v in x.items()}
        var = sum((i-means[j])**2 for j in x for i in x[j]) / (sum(map(len,x.values()))-2)
        pairs[a+"/"+b] = dict(means=means,variance=max(4,var),n={j:len(v) for j,v in x.items()},
                              span=[min(x[a]+x[b]),max(x[a]+x[b])])
    return dict(panel=priors(train), population=priors(frame, True), ll=ll, pairs=pairs,
                training_size=len(train), learned=discriminant(train))


def normalize(v):
    z = fsum(v.values())
    return {k:x/z for k,x in v.items()}


def rank(p, n=3):
    return sorted(p,key=lambda k:(-p[k],k))[:n]


def class_prob(p, conditional=True):
    values = {k:fsum(p[j] for j in p if CLASS[j]==k) for k in KNOWN}
    return normalize(values) if conditional else dict(values, OTHER=p.get("OTHER",0))


def predict(model, cat, q=None, *, population=True, arm="norm", items=None):
    """q must come from the matching rubric. OTHER is never a specific journal."""
    if arm not in ARMS:
        raise ValueError("unknown model")
    g = field(cat)
    if g is None:
        raise ValueError(f"unrecognized subject {cat}")
    head = model["population" if population else "panel"]
    p0 = head["base"] if arm in ("base","score") else head["by_category"].get(
        cat,head["by_field"].get(g,head["base"]))
    if arm in ("base","field") or q is None:
        return p0.copy()
    if not 0<=q<=100:
        raise ValueError("bad q")
    if arm=="learned":
        if items is None:
            raise ValueError("learned model requires all seven leaves")
        fitted = model["learned"]
        tilt = fitted["intercept"] + fsum(fitted["slopes"][k]*(float(items[k])-80)/10 for k in LEAVES)
        logits = {"A":tilt,"B":tilt,"C":0.0}
    else:
        m = model["ll"]["raw" if arm=="score" else arm]
        x = adjusted(q,g,m["offsets"])
        logits = {k:-(x-a)**2/(2*m["variance"]) for k,a in m["means"].items()}
    peak = max(logits.values())
    w = normalize({j:p0[j]*exp(logits[CLASS[j]]-peak) for j in JOURNALS})
    if population:
        other = p0["OTHER"]
        return dict({j:p*(1-other) for j,p in w.items()}, OTHER=other)
    return w


def pair_predict(model, name, qnorm):
    m = model["pairs"][name]
    v = {j:-(qnorm-x)**2/(2*m["variance"]) for j,x in m["means"].items()}
    return normalize({j:exp(l-max(v.values())) for j,l in v.items()})

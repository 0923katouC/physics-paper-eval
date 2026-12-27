"""Train only on old abstracts and apply the vocabulary to masked, unordered evidence."""
import argparse
from collections import Counter, defaultdict
import gzip
from inspect import signature
import json
import math
from pathlib import Path
import re
import warnings
from zipfile import ZipFile

import numpy as np
from scipy.special import logsumexp
from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_extraction.text import TfidfVectorizer, ENGLISH_STOP_WORDS
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from paired.draw import quota
from paper_eval.catalog import ROOT, CLASS, rows, write, file_hash
from paper_eval.matched import OMIT, SPELL, STYLE
from venue import DATA, OUT
from venue.material import material, manifest, preserve

YEARS = ("2019", "2021")
EXTRA = set("""nature astron lett science sciences advances communications letter letters rapid report reports
    papers highlight highlights editor editors author affiliation affiliations collaboration
    copyright submitting corrected institute department university publisher publishing ieee elsevier
    iop springer aps aas aastex online accepted acceptance submission physics physical review
    revlett revd revx revc revb reva astrophysj physlett physl physrep jcap jhep mnras apjl apjs apj prd prl prx prxquantum pra prb prc prr pre cqg plb epjc njp
    aj pasj psj scipost scipostphys physrev physrevlett physrevd astron astrophys
    http https com org doi arxiv version volume page pages references supplement supplementary
    current introduction abstract keywords aims parameter appendix ref equation equations eqs
    figs figure figures table tables manuscript acknowledgments acknowledgements""".split())
EXTRA.update(j.lower() for j in CLASS if j != "OTHER")
STOP = EXTRA | STYLE | set(ENGLISH_STOP_WORDS)
CLEAN = re.compile(r"""(?:\bnature\s+(?:astronomy|physics|communications)\b|\bscience\s+advances\b|"""
                   r"""\b(?:the\s+)?(?:astronomical|astrophysical)\s+journal(?:\s+(?:letters|supplement))?\b|"""
                   r"""\bphys(?:ical)?\.?\s*rev(?:iew)?\.?\s*(?:lett(?:ers)?|[abcdex]|applied|fluids|materials)\b|"""
                   r"""(?:\bmonthly notices of the royal astronomical society\b|astronomy\s*(?:&|and)\s*astrophysics)|10\.\d{4,9}/\S+|[\w.+-]+@[\w.-]+|https?://\S+|www\.\S+|"""
                   r"""\barxiv\s*:\s*\S+|\b(?:19|20)\d\d[A-Z][a-zA-Z\d.]{8,})""", re.I)
SHAPE = re.compile(r"\b[a-z]{3,}\b")
REF = list(r for r in quota("2023") if r[0]=="main")
DESIGN = {(c,j):n for _,f,c,j,n in REF}
FIELDS = {c:f for _,f,c,j,n in REF}
POOL = {c:sorted(j for t,j in DESIGN if t==c) for c in FIELDS}
COEFFICIENTS = OUT/"lexicon.json.gz"


def tokenize(s):
    s = OMIT.sub(" ", CLEAN.sub(" ", s)).lower()
    return [w for t in SHAPE.findall(s) if (w:=SPELL.get(t,t)) not in STOP]


def historical(archive, frame, folder):
    meta = json.loads((ROOT/"data/frame.json").read_text())
    if file_hash(archive)!=meta["archive_sha256"] or file_hash(frame)!=meta["eligible_sha256"]:
        raise ValueError("Use the fixed archive and the original deduplicated frame")
    chosen = {r["id"]: r for r in rows(frame) if r["year"] in YEARS
              and (r["category"],r["journal"]) in DESIGN}
    assert len(chosen) == len({r["title_key"] for r in chosen.values()})
    assert len(chosen) == len({r["doi"] for r in chosen.values()})
    folder.mkdir(exist_ok=True, parents=True)
    path = folder/"history.jsonl"
    totals = Counter()
    seen = set()
    with ZipFile(archive) as z, z.open("arxiv-metadata-oai-snapshot.json") as raw, \
            path.open("w",encoding="utf8") as out:
        for line in raw:
            m = re.search(rb'"id"\s*:\s*"((?:19|21)\d\d\.\d{5})"', line[:80])
            if not m or (key:=m[1].decode()) not in chosen:
                continue
            item = chosen[key]
            assert key not in seen
            seen.add(key)
            doc = json.loads(line)
            assert doc["id"]==key and doc["doi"].strip().lower()==item["doi"]
            c,j,y = item["category"],item["journal"],item["year"]
            assert y in YEARS and doc["categories"].split()[0]==c
            row = dict(year=y, category=c, journal=j, words=tokenize(doc["abstract"]))
            totals[y,c,j] += 1
            out.write(json.dumps(row, separators=(",",":"))+"\n")
    assert seen == set(chosen) and {k[1:] for k in totals}==set(DESIGN)
    DATA.mkdir(exist_ok=True, parents=True)
    write(DATA/"history.csv", [dict(year=y,category=c,field=FIELDS[c],journal=j,n=v)
          for (y,c,j),v in sorted(totals.items())])
    preserve(DATA/"history.json",dict(n=len(chosen),years=list(YEARS),sha256=file_hash(path),
             archive=meta["archive_sha256"],frame=meta["eligible_sha256"]))
    print("Independent training rows by year",Counter(r["year"] for r in chosen.values()),flush=True)


def linear(records, joint=False):
    """Joint two-group logit or one of 26 local multiclass logits."""
    n=len(records)
    keys = [(r["category"],r["journal"]) for r in records]
    counts = Counter(keys)
    if joint:
        labels = ["AB" if CLASS[j]!="C" else "C" for c,j in keys]
        # Limit inverse-frequency leverage and keep the two sides equal in every category.
        mass = {k:DESIGN[k]*n/480 * counts[k]/(counts[k]+16) for k in counts}
        sums = Counter()
        for (c,j),v in mass.items(): sums[c, CLASS[j]!="C"]+=v
        weights = [mass[c,j]*min(sums[c,True],sums[c,False])/
                   (sums[c,CLASS[j]!="C"]*counts[c,j]) for c,j in keys]
        prior = {"AB":0., "C":0.}
    else:
        labels = [j for c,j in keys]
        weights = [1/(counts[k]+16) for k in keys]
        prior = {j:math.log(v/(v+16)) for (c,j),v in counts.items()}
    w=np.asarray(weights, dtype=float)
    w/=w.mean()
    tf=TfidfVectorizer(analyzer=lambda x:x, min_df=6 if joint else 2,
                       sublinear_tf=True, max_features=20000 if joint else 4800)
    mat=tf.fit_transform([r["words"] for r in records])
    param={"alpha":.5} if "alpha" in signature(LogisticRegression).parameters else {"C":2.}
    clf=LogisticRegression(solver="lbfgs",tol=1e-7,max_iter=600,**param)
    with warnings.catch_warnings(), threadpool_limits(limits=1):
        warnings.simplefilter("error", ConvergenceWarning)
        clf.fit(mat,labels,sample_weight=w)
    names=list(clf.classes_)
    intercept=clf.intercept_
    coeff=clf.coef_
    if len(names)==2:
        intercept=np.r_[0.,intercept]
        coeff=np.vstack([np.zeros_like(coeff),coeff])
    # Coefficients shared by all alternatives cancel in log odds.
    intercept=intercept-np.array([prior[j] for j in names])
    beta=(coeff[1:]-coeff[0]).T.round(7)
    bias=(intercept[1:]-intercept[0]).round(7)
    train_logits=mat@np.vstack([np.zeros((1,mat.shape[1])),beta.T]).T+np.r_[0.,bias]
    assert np.isfinite(train_logits).all()
    terms={str(t):[float(vi),*row] for t,vi,row in
           zip(tf.get_feature_names_out(),tf.idf_.round(7),beta.tolist(),strict=True)}
    assert not set(terms)&STOP
    fit=dict(labels=names, bias=bias.tolist(), terms=terms, n=n)
    for i in range(min(n,12)):
        raw=logits(Counter(records[i]["words"]),fit)
        assert np.allclose(list(raw.values()),train_logits[i],atol=1e-6)
    return fit


def train(folder):
    src=folder/"history.jsonl"
    seal=json.loads((DATA/"history.json").read_text())
    assert file_hash(src)==seal["sha256"]
    items=[json.loads(s) for s in src.read_text(encoding="utf8").splitlines()]
    assert len(items)==seal["n"] and all(s["year"] in YEARS for s in items)
    groups=defaultdict(list)
    for r in items: groups[r["category"]].append(r)
    assert set(groups)==set(POOL)
    model=dict(joint=linear(items,True),local={})
    for cat in sorted(POOL):
        model["local"][cat]=linear(groups[cat])
        assert model["local"][cat]["labels"]==POOL[cat]
    model["preprocess"]=dict(stop=sorted(STOP),spelling=SPELL,omit=OMIT.pattern,clean=CLEAN.pattern)
    blob=json.dumps(model,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    OUT.mkdir(exist_ok=True,parents=True)
    if COEFFICIENTS.exists():
        if gzip.decompress(COEFFICIENTS.read_bytes())!=blob:
            raise ValueError("Historical fit differs from archive")
    else:
        COEFFICIENTS.write_bytes(gzip.compress(blob,compresslevel=9,mtime=0))
    print("Lexicon",len(items),"abstracts",len(model["local"]),"categories",
          COEFFICIENTS.stat().st_size,"bytes",file_hash(COEFFICIENTS))


def load():
    return json.loads(gzip.decompress(COEFFICIENTS.read_bytes()))


def logits(words, m):
    z=[]
    for t,v in sorted(words.items()):
        if t not in m["terms"]:continue
        idf,*coefs=m["terms"][t]
        z.append(((1+math.log(v))*idf,coefs))
    norm=math.sqrt(math.fsum(v*v for v,c in z)) or 1.
    return {m["labels"][0]:0., **{label:b+math.fsum(v*coefs[k] for v,coefs in z)/norm
            for k,(label,b) in enumerate(zip(m["labels"][1:],m["bias"],strict=True))}}


def encode(words, cat, lex):
    """Keep only predictive evidence, not article text or identifiers, in the release."""
    local=lex["local"][cat]
    g=logits(words,lex["joint"])
    j=logits(words,local)
    hits=sum(v for w,v in words.items() if w in lex["joint"]["terms"])
    local_hits=sum(v for w,v in words.items() if w in local["terms"])
    return dict(global_logit=round(g["AB"]-g["C"],8),
                journal_logits={k:round(v,8) for k,v in j.items()},
                global_hits=hits, local_hits=local_hits)


def side_logit(signals, shares):
    """Marginalize journal likelihoods using only within-side design frequencies."""
    x=signals["journal_logits"]
    assert set(x)==set(shares)
    def score(positive):
        return float(logsumexp([x[j]+math.log(shares[j]) for j in x if (CLASS[j]!="C")==positive]))
    return score(True)-score(False)


def packets(pack):
    from levels.design import DATA as BASE
    lex=load()
    trial=[*rows(BASE/"training.csv"),*rows(BASE/"queries.csv")]
    assert len(trial)==720 and all("journal" not in r for r in trial[240:])
    table=manifest()
    signals={}
    for r in trial:
        key=r["blind"]
        obj=material(pack,key,table[key])
        words=Counter(tokenize(" ".join(obj["items"])))
        signals[key]=encode(words,r["category"],lex)
    assert set(signals)==set(table)
    preserve(DATA/"signals.json",signals)
    print("v1 excerpt features",len(signals),file_hash(DATA/"signals.json"))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("extract","train","packets"))
    p.add_argument("path",type=Path)
    p.add_argument("--frame",type=Path)
    p.add_argument("--archive",type=Path)
    a=p.parse_args()
    if a.stage=="extract": historical(a.archive,a.frame,a.path)
    elif a.stage=="train":train(a.path)
    else:packets(a.path)

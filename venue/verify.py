"""Independent audit of cohort identity, score arithmetic, probabilities and reported metrics."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import log_loss, accuracy_score, roc_auc_score, brier_score_loss

from levels.design import DATA as BASE
from paper_eval.catalog import CLASS, ROOT, rows
from paper_eval.score import LEAVES
from venue import DATA, OUT
from venue.freeze import replay
from venue.material import manifest, material
from venue.model import NAMES
from venue.text import FIELDS,POOL,DESIGN,load
from venue.use import forecast


def near(x,y,tol=1.e-10):
    assert abs(float(x)-float(y))<tol,(x,y)


def metrics():
    data=list(rows(OUT/"papers.csv"))
    targets={r["blind"]:r for r in rows(BASE/"outcomes.csv")}
    scores={r["blind"]:r for r in rows(DATA/"ratings.csv")}
    others={(r["blind"],r["arm"]):r for r in rows(BASE/"ratings.csv")}
    published={r["blind"]:r for r in rows(BASE/"registration.csv")}
    pred={r["blind"]:r for r in json.loads((OUT/"predictions.json").read_text())}
    assert len(data)==len(pred)==len(targets)==480 and set(pred)==set(targets)
    assert Counter((r["category"],r["journal"]) for r in data)==DESIGN
    assert len({r["id"] for r in data})==480
    common=set()
    for r in data:
        b=r["blind"]
        for key in ("id","doi","category","field","journal","position"):
            assert r[key]==targets[b][key]
        assert r["field"]==FIELDS[r["category"]]
        assert r["position"]==CLASS[r["journal"]]
        assert int(r["strict"])==int(not scores[b]["flag"] and published[b]["source_clean"]=="1")
        assert all(r[k]==scores[b][k] for k in LEAVES)
        if r["q"]:
            terms=np.array([int(r[k]) for k in LEAVES])
            q=np.average(terms,weights=[25,3.5,19.25,3.5,20,13,2])
            near(r["q"],q)
            if all(others[b,a]["S"] for a in ("old","new","level")):common.add(b)
        else:assert scores[b]["task"]=="X" and pred[b]["q"] is None
        for k in NAMES:
            m=pred[b]["models"][k]
            pr=m["prob"]
            assert set(pr)==set(POOL[r["category"]]) and all(0<p<1 for p in pr.values())
            near(sum(pr.values()),1)
            near(sum(p for j,p in pr.items() if CLASS[j]!="C"),m["p"])
            near(r[k+"_p_AB"],m["p"])
            near(r[k+"_actual_p"],pr[r["journal"]])
            assert r[k+"_first"]==min(pr,key=lambda j:(-pr[j],j))
            assert int(r[k+"_correct"])==int((m["p"]>=.5)==(r["position"]!="C"))
        near(r["v22_p_AB"],r["scope_p_AB"])
        if not r["q"]:
            near(r["combined_p_AB"],.5)
            assert r["recommendation"]=="abstain"
    results={}
    for row in rows(OUT/"metrics.csv"):
        sample,field,m=row["sample"],row["field"],row["method"]
        sub=[r for r in data if (field=="全部" or r["field"]==field)
             and (sample=="all" or r["q"])
             and (sample not in ("common","field_common") or r["blind"] in common)
             and (sample!="strict" or r["strict"]=="1")]
        assert len(sub)==int(row["n"])
        y=np.array([r["position"]!="C" for r in sub],int)
        p=np.array([float(r[m+"_p_AB"]) for r in sub])
        cat=np.array([r["category"] for r in sub])
        near(row["loss"],log_loss(y,p,labels=[0,1]))
        near(row["accuracy"],accuracy_score(y,p>=.5))
        near(row["brier"],brier_score_loss(y,p))
        near(row["sensitivity"],np.mean(p[y==1]>=.5))
        near(row["specificity"],np.mean(p[y==0]<.5))
        near(row["J_gap"],100*(np.median(p[y==1])-np.median(p[y==0])))
        assert int(row["correct"])==int(sum((p>=.5)==y))
        conf=(p<=.2)|(p>=.8)
        assert int(row["high_n"])==int(conf.sum())
        assert int(row["high_correct"])==int(((p[conf]>=.5)==y[conf]).sum())
        within=[]
        for c in sorted(set(cat)):
            idx=cat==c
            if len(set(y[idx]))!=2:continue
            within.append((roc_auc_score(y[idx],p[idx]),sum(DESIGN[c,j] for j in POOL[c])))
        near(row["within_auc"],np.average([v for v,n in within],weights=[n for v,n in within]))
        actual=np.array([float(r[m+"_actual_p"]) for r in sub])
        near(row["venue_loss"],-np.log(actual).mean())
        near(row["within_side_loss"],-np.log(actual/np.where(y,p,1-p)).mean())
        tops=np.array([r[m+"_first"]==r["journal"] for r in sub])
        near(row["top1"],tops.mean())
        assert int(row["first"])==int(tops.sum())
        results[sample,field,m]=row
    for d in rows(OUT/"contrasts.csv"):
        a,b=[results[d["sample"],d["field"],d[k]] for k in ("method","reference")]
        for k in ("loss","within_auc","accuracy","venue_loss","within_side_loss","top1","brier","J_gap"):
            near(d[k],float(a[k])-float(b[k]))
        for k,n in (("venue","first"),("group","correct")):
            assert int(d[k+"_gained"])-int(d[k+"_lost"])==int(a[n])-int(b[n])
    print("Verified",len(results),"subsets and methods, 480 outcomes, paired changes and denominators")


def parity(pack,dest):
    """Optional private input for testing the browser. Never publish the evidence."""
    if dest.resolve().is_relative_to(ROOT.resolve()) or dest.exists():
        raise ValueError("Choose a fresh path outside the project for the private browser check")
    meta=manifest()
    ratings={r["blind"]:r for r in rows(DATA/"ratings.csv")}
    forecasts={r["blind"]:r["models"] for r in json.loads((OUT/"predictions.json").read_text())}
    model=json.loads((OUT/"model.json").read_text())
    lex=load()
    vectors=[]
    for doc in [*rows(BASE/"training.csv"),*rows(BASE/"queries.csv")]:
        c,b=doc["category"],doc["blind"]
        text=" ".join(material(pack,b,meta[b])["items"])
        s=ratings[b]
        if not s["S"]:continue
        v=[int(s[k]) for k in LEAVES]
        a=forecast(c,v,text,model=model,lex=lex)
        if b in forecasts:
            for m,q in a["methods"].items():
                near(q["p_AB"],forecasts[b][m]["p"])
                for j,p in q["candidates"].items():
                    near(p,forecasts[b][m]["prob"][j])
            if forecasts[b]["combined"]["used"]=="combined":
                assert a["has_text"]
        vectors.append(dict(c=c,v=v,t=text,r=a))
    with dest.open("x",encoding="utf8") as f:json.dump(vectors,f)
    print("Checked production Python inference on real v1 inputs",len(vectors))


def history():
    lex=load()
    counts=list(rows(DATA/"history.csv"))
    assert set(r["year"] for r in counts)=={"2019","2021"}
    assert sum(int(r["n"]) for r in counts)==lex["joint"]["n"]==46998
    assert set(lex["local"])==set(POOL)
    for c,model in lex["local"].items():
        assert model["n"]==sum(int(r["n"]) for r in counts if r["category"]==c)
        assert model["labels"]==POOL[c]
    print("26 category vocabularies, 34 journals, 12 fields, independent training years verified")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pack",type=Path)
    p.add_argument("--vectors",type=Path)
    a=p.parse_args()
    if bool(a.pack)!=bool(a.vectors):p.error("Provide both --pack and --vectors")
    history()
    replay()
    metrics()
    if a.pack:parity(a.pack,a.vectors)

"""Independent end-to-end numerical and provenance audit. Never needs a held-out PDF."""
from __future__ import annotations
import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import hashlib
import math
import numpy as np
from sklearn.metrics import accuracy_score, balanced_accuracy_score, brier_score_loss, log_loss, roc_auc_score
from paper_eval.catalog import DATA,RESULTS,CLASS,rows,write,file_hash
from paper_eval.score import RULES,LEAVES
from paired.draw import TABLE,OUT,BATCHES,engines,key,quota
from paired.freeze import verify,replay
from paired.review_audit import validate_reviews
from paired.model import VARIANTS
from paired.journals import FOCUS


def source_hashes():
    split=list(rows(TABLE/"training.csv"))+list(rows(TABLE/"outcomes.csv"))
    trial=list(rows(TABLE/"masked.csv"))
    earlier=list(rows(RESULTS/"all_papers.csv"))
    assert len(split)==len(trial)==936
    assert sorted(r["blind"] for r in split)==[r["blind"] for r in trial]
    for k in ("id","doi"):
        assert len({r[k] for r in split+earlier})==len(split)+len(earlier)
    for r in split:
        assert r["year"] in ("2020","2023")
        assert r["split"]=={"2020":"fit","2023":"holdout"}[r["year"]]
        assert r["blind"]==key("article",r["id"])[:12]
        assert r["position"]==CLASS[r["journal"]]
    size=Counter((r["year"],r["panel"],r["field"],r["category"],r["journal"]) for r in split)
    for yr in ("2020","2023"):
        for panel,subject,category,journal,n in quota(yr):
            assert size.pop((yr,panel,subject,category,journal))==n
    assert not size
    with TemporaryDirectory() as td:
        dest=Path(td)/"key.csv"
        write(dest,sorted(split,key=lambda r:r["blind"]))
        d=json.loads((TABLE/"draw.json").read_text())
        assert file_hash(dest)==d["key"] and file_hash(TABLE/"cells.csv")==d["cells"]
    controls={r["blind"]:r for r in rows(TABLE/"registration.csv")}
    assert len(controls)==936
    assert len({u["corrected_doi"] for u in controls.values()})==936
    assert len({x["sha256_pdf"] for x in rows(TABLE/"packets.csv")})==936
    print("Verified draw, prior exclusion, matched quotas and document identity",len(split))


def transcript(engine):
    validate_reviews(engine)
    meta=json.loads((TABLE/(engine+"_review.json")).read_text())
    entries=list(rows(TABLE/(engine+"_ratings.csv")))
    assert len({r["alias"] for r in entries})==2880
    for name in BATCHES:
        raw=hashlib.sha256()
        for r in (r for r in entries if r["arm"]==name):
            note=r["evidence"]
            if note.startswith(("'=","'+","'-","'@")):note=note[1:]
            line=dict(n=int(r["order"]),alias=r["alias"],task=r["task"],
                  values=[int(r[k]) for k in LEAVES] if r["S"] else [],
                  refs=[int(v) for v in r["refs"].split(",") if v],flag=r["flag"] or "-",note=note)
            raw.update((json.dumps(line,ensure_ascii=False,sort_keys=True)+"\n").encode())
        assert raw.hexdigest()==meta["arms"][name]["output_sha256"],name
    print("Round-trip to submitted worksheets",engine,len(entries))


def compare(x,y):
    assert math.isclose(float(x),float(y),abs_tol=1e-10,rel_tol=1e-10),(x,y)


def check(engine):
    verify(engine)
    transcript(engine)
    record=list(rows(OUT/(engine+"_papers.csv")))
    assert len(record)==936
    label={r["blind"]:r for r in rows(TABLE/"outcomes.csv")}
    raw=[p for p in json.loads((OUT/engine/"predictions.json").read_text())]
    assert len({p["blind"] for p in raw})==len(raw)==624
    assert set(label)=={p["blind"] for p in raw}
    for p in raw:
        assert set(p)<=set(("blind","models","topic"))
        for t in p["models"].values():
            assert "journal" not in t and "id" not in t and "doi" not in t
            compare(sum(t["prob"].values()),1)
            assert min(t["prob"].values())>=0
    for r in record:
        for arm in BATCHES:
            if r[arm+"_S"]=="":
                assert not r[arm+"_q"]
                continue
            weight=RULES[VARIANTS[arm][1]]
            value=sum(weight[k]*int(r[arm+"_"+k]) for k in LEAVES)/sum(weight[k] for k in LEAVES)
            compare(value,r[arm+"_q"])
    test=[p for p in raw if label[p["blind"]]["panel"]=="main"]
    assert len(test)==480
    for row in rows(OUT/"metrics.csv"):
        if row["reader"]!=engine or row["sample"] not in ("old_new","old_anchor","common","all","field"):continue
        arms={"old_new":("old","new"),"old_anchor":("old","anchor")}.get(row["sample"],BATCHES)
        sub=[p for p in test if (row["sample"]=="all" or all(p["models"][a]["q"] is not None for a in arms))
             and (row["field"]=="全部" or label[p["blind"]]["field"]==row["field"])]
        assert len(sub)==int(row["n"])
        arm=row["arm"]
        name=arm.removesuffix("_learned")
        output=[p["models"][name] for p in sub]
        y=np.asarray([int(label[p["blind"]]["position"]!="C") for p in sub])
        prob=np.asarray([u["learned" if name!=arm else "p"] for u in output])
        compare(row["accuracy"],accuracy_score(y,prob>=.5))
        compare(row["balanced"],balanced_accuracy_score(y,prob>=.5))
        compare(row["loss"],log_loss(y,prob,labels=[0,1]))
        compare(row["brier"],brier_score_loss(y,prob))
        if row["sample"]=="all":continue
        q=np.asarray([u["q"] for u in output]) if name==arm else 100*prob
        compare(row["auc"],roc_auc_score(y,q))
        cat=np.array([label[p["blind"]]["category"] for p in sub])
        counts=Counter(label[p["blind"]]["category"] for p in test)
        weighted=[]
        for c in np.unique(cat):
            ix=cat==c
            if len(np.unique(y[ix]))>1:
                weighted.append((counts[c],roc_auc_score(y[ix],q[ix])))
        compare(row["within_auc"],sum(m*k for m,k in weighted)/sum(m for m,k in weighted))
        compare(row["gap"],np.median(q[y==1])-np.median(q[y==0]))
    same=[p for p in raw if label[p["blind"]]["panel"]=="scope"
          and all(p["models"][a]["q"] is not None for a in BATCHES)]
    for row in rows(OUT/"scope.csv"):
        if row["reader"]!=engine or row["group"]!="all":continue
        arm=row["arm"]
        ps=[s["topic"] if arm=="topic" else s["models"][arm]["prob"] for s in same]
        labs=[sorted(p).index(label[s["blind"]]["journal"]) for p,s in zip(ps,same)]
        score=np.asarray([[v[k] for k in sorted(v)] for v in ps])
        assert len(ps)==int(row["n"]) and np.sum(np.argmax(score,axis=1)==labs)==int(row["correct"])
        compare(log_loss(labs,score,labels=[0,1,2]),row["loss"])
    look=[r for r in rows(OUT/"journal_pairs.csv") if r["reader"]==engine]
    shared=[r for r in record if r["panel"]=="main" and r["split"]=="holdout" and all(r[a+"_q"] for a in BATCHES)]
    for case in look:
        a,b=case["pair"].split("/")
        if (a,b) not in FOCUS:continue
        x=case["arm"]+"_q"
        v=[float(u[x])-float(r[x]) for u in shared if u["journal"]==a
           for r in shared if r["journal"]==b and r["category"]==u["category"]]
        assert len(v)==int(case["pairs"])
        compare(np.mean(v),case["mean_gap"])
        compare(np.mean([1. if t>0 else .5 if t==0 else 0. for t in v]),case["auc"])
    print("Independent predictive metrics and matched pair checks",engine,len(record))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--replay",action="store_true")
    p.add_argument("--transcript",choices=["codex","repeat"])
    a=p.parse_args()
    if a.transcript:transcript(a.transcript)
    else:
        source_hashes()
        for who in engines():
            if a.replay:replay(who)
            check(who)

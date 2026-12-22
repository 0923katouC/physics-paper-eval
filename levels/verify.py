"""Verify independent 2022 sample, raw decision levels, probability forecasts and metrics."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import numpy as np
from sklearn.metrics import roc_auc_score,log_loss,accuracy_score
from paper_eval.catalog import ROOT,rows,write,file_hash
from paper_eval.score import RULES,LEAVES
from levels.design import ARMS,DATA,OUT,h,SCORES
from levels.lock import replay,VERSIONS,raw_scores
from levels.packets import order,alias


def grades():
    info=json.loads((DATA/"review.json").read_text())
    assert info["ratings"]==file_hash(DATA/"ratings.csv")
    packets={r["blind"]:r for r in rows(DATA/"packets.csv")}
    ratings=list(rows(DATA/"ratings.csv"))
    assert len(ratings)==2160 and len(set(t["alias"] for t in ratings))==2160
    for arm in ARMS:
        digest=hashlib.sha256()
        subset=[r for r in ratings if r["arm"]==arm]
        for b,r in zip(order(arm,packets),subset,strict=True):
            assert r["blind"]==b and r["alias"]==alias(arm,b)
            x=raw_scores(r)
            v=x if arm!="level" else [SCORES.index(u) for u in (x or [])]
            refs=[int(i) for i in r["refs"].split(",") if i]
            pg=packets[b]["pages"].split(",")
            assert sorted({int(pg[n-1]) for n in refs})==[int(i) for i in r["pages"].split(",") if i]
            u=dict(n=int(r["order"]),alias=r["alias"],task=r["task"],values=v or [],refs=refs,
                   flag=r["flag"] or "-",note=r["evidence"])
            digest.update((json.dumps(u,ensure_ascii=False,sort_keys=True)+"\n").encode())
        assert digest.hexdigest()==info["worksheets"][arm]
    print("Reconstructed 2160 raw worksheet lines including original levels")


def check():
    grades()
    replay()
    sel=list(rows(DATA/"training.csv"))+list(rows(DATA/"outcomes.csv"))
    initial=[*rows(ROOT/"data/paired/training.csv"),*rows(ROOT/"data/paired/outcomes.csv"),
             *rows(ROOT/"results/all_papers.csv")]
    assert len(sel)==len(set(r["id"] for r in sel))==720
    base=[r for r in sel if r["split"]=="fit"]
    hold=[r for r in sel if r["split"]=="holdout"]
    assert len(base)==240 and len(hold)==480 and all(r["year"]=="2022" for r in hold)
    for k in ("id","doi"):
        assert not {r[k] for r in initial}&{r[k] for r in hold}
    assert all(h("mask",r["id"])[:12]==r["blind"] for r in hold)
    previous={r["code"]:r for r in rows(ROOT/"data/paired/packets.csv")}
    matches={r["blind"]:r for r in rows(DATA/"packets.csv")}
    for k in ("sha256_pdf","sha256_packet"):
        assert all(previous[r["blind"]][k]==matches[r["blind"]][k] for r in base)
    assert len({r["sha256_pdf"] for r in matches.values()})==720
    assert not {matches[r["blind"]]["sha256_pdf"] for r in hold}&(
        {r["sha256_pdf"] for r in previous.values()}|{r["pdf_sha256"] for r in rows(ROOT/"results/all_papers.csv")})
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"key.csv"
        write(path,sorted(sel,key=lambda r:r["blind"]))
        assert file_hash(path)==json.loads((DATA/"draw.json").read_text())["key"]
    allrows=list(rows(OUT/"papers.csv"))
    assert len(allrows)==720
    for r in allrows:
        for arm in ARMS:
            if not r[arm+"_q"]:continue
            w=RULES[VERSIONS[arm]]
            u=[int(r[arm+"_"+k]) for k in LEAVES]
            val=sum(x*w[k] for k,x in zip(LEAVES,u))/sum(w[k] for k in LEAVES)
            assert abs(val-float(r[arm+"_q"]))<1e-10
            if arm=="level":assert u==[SCORES[int(z)] for z in r["grades"].split(",")]
    pool=[r for r in allrows if r["split"]=="holdout"]
    sizes=Counter(r["category"] for r in pool)
    for m in rows(OUT/"metrics.csv"):
        if m["sample"] not in ("old_level","old_new","common","field","all") or m["arm"] not in ARMS:continue
        requested={"old_level":["old","level"],"old_new":["old","new"]}.get(m["sample"],ARMS)
        a=[s for s in pool if (m["sample"]=="all" or all(s[k+"_q"] for k in requested))
           and (m["field"]=="全部" or s["field"]==m["field"])]
        assert len(a)==int(m["n"])
        y=np.array([r["position"]!="C" for r in a],dtype=int)
        p=np.array([float(r[m["arm"]+"_p_AB"]) for r in a])
        assert abs(log_loss(y,p,labels=[0,1])-float(m["loss"]))<1e-10
        assert abs(accuracy_score(y,p>=.5)-float(m["accuracy"]))<1e-10
        if m["sample"]=="all":continue
        score=np.array([float(r[m["arm"]+"_q"]) for r in a])
        cat=np.array([r["category"] for r in a])
        vals=[(sizes[c],roc_auc_score(y[cat==c],score[cat==c])) for c in np.unique(cat)
              if len(set(y[cat==c]))==2]
        assert abs(sum(n*x for n,x in vals)/sum(n for n,_ in vals)-float(m["within_auc"]))<1e-10
        assert abs(np.median(score[y==1])-np.median(score[y==0])-float(m["gap"]))<1e-10
    print("2022 identities, all level conversions and predictive metrics verified")


if __name__=="__main__":check()

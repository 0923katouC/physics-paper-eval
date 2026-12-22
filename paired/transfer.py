"""Supplementary cross-reading calibration and simple replication averaging."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from paired.draw import BATCHES,OUT,TABLE,HERE,ROOT,save,engines
from paired.freeze import verify
from paired.model import chance
from paired.statistics import bootstrap,strat_auc,binary,row_with_intervals,wilson
from paper_eval.catalog import file_hash,rows,write

RULES=("initial","reuse","aligned","refit","average")
CONTRASTS=(("reuse","refit"),("aligned","refit"),("aligned","reuse"),
           ("average","initial"),("average","refit"))


def forecasts(path):
    assert engines()==("codex","repeat")
    models={e:json.loads((OUT/e/"models.json").read_text()) for e in engines()}
    estimates={e:{r["blind"]:r["models"] for r in json.loads((OUT/e/"predictions.json").read_text())}
               for e in engines()}
    records=[]
    for r in rows(TABLE/"queries.csv"):
        if r["panel"]!="main":continue
        b=r["blind"]
        for a in BATCHES:
            p,q=[estimates[e][b][a] for e in engines()]
            old,new=[models[e][a]["score"] for e in engines()]
            if p["q"] is not None and q["q"] is not None:
                x=old["center"][0]+old["scale"][0]*(q["q"]-new["center"][0])/new["scale"][0]
                d=dict(initial=p["p"],reuse=chance(old,q["q"]),aligned=chance(old,x),refit=q["p"],
                       average=(p["p"]+q["p"])*.5)
            else:
                d=dict.fromkeys(RULES,None)
            records.append(dict(blind=b,arm=a,**d))
    assert len(records)==1440
    write(path,records)


def hashes():
    for e in engines():verify(e)
    files=[OUT/e/"lock.json" for e in engines()]+[HERE/"transfer.py",ROOT/"docs/paired-transfer.zh.md",
                                                 OUT/"transfer_predictions.csv"]
    return {str(f.relative_to(ROOT)):file_hash(f) for f in files}


def seal():
    p=OUT/"transfer_lock.json"
    if p.exists():raise ValueError("Already sealed")
    forecasts(OUT/"transfer_predictions.csv")
    save(p,hashes())
    print("Transfer lock",file_hash(p))


def replay():
    assert hashes()==json.loads((OUT/"transfer_lock.json").read_text())
    with TemporaryDirectory() as t:
        path=Path(t)/"predictions.csv"
        forecasts(path)
        assert file_hash(path)==file_hash(OUT/"transfer_predictions.csv")
    print("Identical transfer forecasts")


def summarize():
    replay()
    data={(r["blind"],r["arm"]):r for r in rows(OUT/"transfer_predictions.csv")}
    a=[r for r in rows(TABLE/"outcomes.csv") if r["panel"]=="main"]
    from collections import Counter
    quota=Counter(r["category"] for r in a)
    a=[r for r in a if all(data[r["blind"],arm]["initial"] for arm in BATCHES)]
    y=np.asarray([r["position"]!="C" for r in a])
    c=np.asarray([r["category"] for r in a])
    w=bootstrap(list(zip(c,y)))
    summary=[]
    delta=[]
    for arm in BATCHES:
        vals={}
        for name in RULES:
            p=np.asarray([float(data[r["blind"],arm][name]) for r in a])
            d,s=binary(y,p,w)
            s["within_auc"]=strat_auc(y,p,c,quota,w)
            v=row_with_intervals(dict(arm=arm,scheme=name,n=len(y),**d),s)
            v["accuracy_lo"],v["accuracy_hi"]=wilson(d["correct"],len(y))
            summary.append(v)
            vals[name]=s
        for name,ref in CONTRASTS:
            diff={k:v-vals[ref][k] for k,v in vals[name].items()}
            delta.append(row_with_intervals(dict(arm=arm,scheme=name,reference=ref,n=len(y)),diff))
    write(OUT/"transfer.csv",summary)
    write(OUT/"transfer_contrasts.csv",delta)
    print("All six available",len(a))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["seal","replay","stats"])
    a=p.parse_args()
    {"seal":seal,"stats":summarize,"replay":replay}[a.action]()

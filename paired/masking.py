"""Extra disclosure-risk sensitivity analysis. No change to predeclared main outputs."""
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np

from paired.draw import BATCHES,TABLE,OUT,ROOT,HERE,engines,save
from paired.model import inputs,VARIANTS,logistic,chance
from paired.freeze import verify
from paired.statistics import bootstrap,binary,row_with_intervals,strat_auc,wilson
from paper_eval.catalog import rows,write,file_hash


def prepare(path):
    excluded={r["blind"] for r in rows(TABLE/"identity_check.csv")}
    assert len(excluded)==8
    train=[r for r in rows(TABLE/"training.csv") if r["panel"]=="main"]
    queries=[r for r in rows(TABLE/"queries.csv") if r["panel"]=="main"]
    out=[]
    for e in engines():
        notes={(r["code"],r["arm"]):r for r in rows(TABLE/(e+"_ratings.csv"))}
        pred={p["blind"]:p["models"] for p in json.loads((OUT/e/"predictions.json").read_text())}
        def retained(r,mode):
            b=r["blind"]
            if b in excluded:return False
            if mode=="no_cues" and any(notes[b,a]["flag"] for a in BATCHES):return False
            return all(notes[b,a]["S"] for a in BATCHES)
        for mode in ("audit_only","no_cues"):
            cal=[r for r in train if retained(r,mode)]
            test=[r for r in queries if retained(r,mode)]
            y=[int(r["position"]!="C") for r in cal]
            for a in BATCHES:
                x=[inputs(notes[r["blind"],a],VARIANTS[a][1])["q"] for r in cal]
                fit=logistic(x,y)
                for r in test:
                    b=r["blind"]
                    q=pred[b][a]["q"]
                    out.append(dict(reader=e,mask=mode,arm=a,blind=b,q=q,calibration=len(x),
                                    original=pred[b][a]["p"],refitted=chance(fit,q)))
    write(path,out)


def signature():
    for e in engines():verify(e)
    files=[TABLE/"identity_check.csv",OUT/"mask_predictions.csv",HERE/"masking.py",
           ROOT/"docs/paired-masking.zh.md"]+[OUT/e/"lock.json" for e in engines()]
    return {str(f.relative_to(ROOT)):file_hash(f) for f in files}


def seal():
    if (OUT/"mask_lock.json").exists():raise FileExistsError("Already sealed")
    prepare(OUT/"mask_predictions.csv")
    save(OUT/"mask_lock.json",signature())
    print("Extra cue check",file_hash(OUT/"mask_lock.json"))


def results():
    with TemporaryDirectory() as td:
        p=Path(td)/"masked.csv"
        prepare(p)
        assert file_hash(p)==file_hash(OUT/"mask_predictions.csv")
    assert signature()==json.loads((OUT/"mask_lock.json").read_text())
    preds=list(rows(OUT/"mask_predictions.csv"))
    key={r["blind"]:r for r in rows(TABLE/"outcomes.csv") if r["panel"]=="main"}
    sizes=Counter(r["category"] for r in key.values())
    out=[]
    for reader,tag,arm in sorted({(r["reader"],r["mask"],r["arm"]) for r in preds}):
        a=[r for r in preds if (r["reader"],r["mask"],r["arm"])==(reader,tag,arm)]
        y=np.array([key[r["blind"]]["position"]!="C" for r in a])
        c=np.array([key[r["blind"]]["category"] for r in a])
        x=np.array([float(r["q"]) for r in a])
        w=bootstrap(list(zip(c,y)))
        for which in ("original","refitted"):
            p=np.array([float(r[which]) for r in a])
            b,series=binary(y,p,w)
            series["within_auc"]=strat_auc(y,x,c,sizes,w)
            rec=row_with_intervals(dict(reader=reader,mask=tag,arm=arm,model=which,n=len(a),
                          calibration=a[0]["calibration"] if which=="refitted" else "",**b),series)
            rec["accuracy_lo"],rec["accuracy_hi"]=wilson(rec["correct"],len(a))
            out.append(rec)
    write(OUT/"mask_check.csv",out)


if __name__=="__main__":
    from argparse import ArgumentParser
    p=ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("seal","stats"))
    if p.parse_args().action=="seal":seal()
    else:results()

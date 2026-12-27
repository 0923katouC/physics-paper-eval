"""Fit, preserve and replay predictions from a training table and blind queries only."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from levels.design import DATA as BASE, OUT as LEVEL
from levels.lock import q, verify as levels_verify
from paired.draw import save
from paper_eval.catalog import ROOT, rows, file_hash, write
from paper_eval.score import LEAVES
from venue import DATA, HERE, OUT, PROMPT
from venue.material import verify as verify_ratings, verify_prefixes
from venue.model import fit, predict, NAMES, OTHERS
from venue.text import COEFFICIENTS

CREATED=("model.json","predictions.json","summary.csv")


def design():
    a=list(rows(BASE/"training.csv"))
    b=list(rows(BASE/"queries.csv"))
    assert len(a)==240 and len(b)==480
    assert all(set(r)=={"blind","field","category"} for r in b)
    assert not {r["blind"] for r in a}&{r["blind"] for r in b}
    return a,b


def collect():
    train,queries=design()
    records={r["blind"]:r for r in rows(DATA/"ratings.csv")}
    signals=json.loads((DATA/"signals.json").read_text())
    aux={(r["blind"],r["arm"]):q(r) for r in rows(BASE/"ratings.csv")}
    assert len(records)==720 and len(aux)==2160 and records.keys()==signals.keys()
    for r in train+queries:
        key=r["blind"]
        t=records[key]
        r.update(items=[int(t[k]) for k in LEAVES] if t["S"] else None,signals=signals[key],
                 other={arm:aux[key,arm] for arm in OTHERS})
    return train,queries


def compute(folder):
    verify_ratings()
    verify_prefixes()
    levels_verify()
    train,queries=collect()
    model=fit(train)
    rows_out=[]
    original={r["blind"]:r["models"] for r in json.loads((LEVEL/"predictions.json").read_text())}
    raw=[]
    for r in queries:
        b=r["blind"]
        z=predict(r,model)
        for a in OTHERS:
            assert abs(z["models"][a]["p"]-original[b][a]["p"])<1e-10
        rows_out.append(dict(blind=b,**z))
        for a in NAMES:
            m=z["models"][a]
            j=sorted(m["prob"],key=lambda t:(-m["prob"][t],t))[0]
            raw.append(dict(blind=b,method=a,used=m["used"],p_AB=m["p"],top=j,top_p=m["prob"][j]))
    folder.mkdir(exist_ok=True,parents=True)
    save(folder/"model.json",model)
    save(folder/"predictions.json",rows_out)
    write(folder/"summary.csv",raw)


def signature():
    paths=([HERE/s for s in ("__init__.py","material.py","text.py","model.py","freeze.py","evaluate.py")]+
           [DATA/s for s in ("input.json","restart.json","ratings.csv","review.json",
                            "signals.json","history.csv","history.json")]+
           [ROOT/s for s in ("docs/venue-protocol.zh.md","docs/venue-model.zh.md","paired/worksheet.py","paper_eval/matched.py",
                             "data/journals.tsv","data/frame.json","paper_eval/catalog.py")]+
           [PROMPT,LEVEL/"lock.json",COEFFICIENTS]+[OUT/k for k in CREATED])
    return {str(p.relative_to(ROOT)):file_hash(p) for p in paths}


def seal():
    if (OUT/"lock.json").exists():
        raise FileExistsError("Predictions already archived. Use replay.")
    if (BASE/"outcomes.csv").exists():
        raise ValueError("Test outcomes are already public. Use replay only.")
    compute(OUT)
    save(OUT/"lock.json",signature())
    verify()


def verify():
    levels_verify()
    assert json.loads((OUT/"lock.json").read_text())==signature()
    print("Independent v2.2 lock",file_hash(OUT/"lock.json"))


def replay():
    verify()
    with TemporaryDirectory() as td:
        new=Path(td)
        compute(new)
        for f in CREATED:
            if (new/f).read_bytes()!=(OUT/f).read_bytes():
                raise ValueError(f"Numeric replay differs for {f}")
    print("Identical 480 x",len(NAMES),"forecasts")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("step",choices=("seal","verify","replay"))
    a=p.parse_args()
    {"seal":seal,"verify":verify,"replay":replay}[a.step]()

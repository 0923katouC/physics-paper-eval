"""Blind review, predict, seal and replay the final time-split calibration check."""
import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from paper_eval.catalog import DATA,RESULTS,ROOT,field,rows,write,file_hash
from paper_eval.matched import OUT,PHYS,POOLS,classify,tokens
from paper_eval.model import add_scores,adjusted
from paper_eval.tempering import VALID,REPORT,temper
from scripts.cards import select
from scripts.lock import save
from scripts.match import freeze
from scripts.ratings import parse


def key(w):
    info=json.loads((VALID/"draw.json").read_text())
    assert info["key"]==file_hash(w/"key.csv") and info["cells"]==file_hash(w/"cells.csv")
    return list(rows(w/"key.csv"))


def card(w,b,more=False):
    path=w/"pdf"/(b+".txt")
    return select(path.read_text(),more) if path.is_file() else []


def queries(w):
    topics=json.loads((OUT/"topics.json").read_text())
    out=[]
    for r in key(w):
        b,c=r["blind"],r["category"]
        txt=" ".join(s for _,s in card(w,b))
        words=Counter(t for t in tokens(txt) if t in topics[c]["terms"])
        out.append(dict(blind=b,category=c,words=words))
    save(VALID/"queries.json",out)


def predict(dest):
    q=json.loads((VALID/"queries.json").read_text())
    ratings=list(rows(VALID/"ratings.csv"))
    assert [r["blind"] for r in q]==[r["blind"] for r in ratings]
    topics=json.loads((OUT/"topics.json").read_text())
    fit=json.loads((OUT/"fit.json").read_text())
    coeff=json.loads((REPORT/"strengths.json").read_text())
    a=[]
    for r,s in zip(q,ratings):
        assert set(r)=={"blind","category","words"}
        c=r["category"]
        if s["S"]:
            x=add_scores(s)["q2"]
            y=adjusted(x,field(c),fit["offsets"])
            p=classify(c,r["words"],y,fit,topics)
            p["calibrated"]=temper(p,coeff["physics" if c in PHYS else "astronomy"])
        else:
            x=y=None
            p={k:{j:0.25 for j in POOLS[c]} for k in ("score","topic","joint","calibrated")}
        a.append(dict(blind=r["blind"],category=c,q=x,adjusted=y,words=sum(r["words"].values()),p=p))
    save(dest/"predictions.json",a)


def verify(new=False):
    freeze(True)
    files=([REPORT/k for k in ("predictions.json","strengths.json")]+
           [VALID/k for k in ("blind_ids.csv","ratings.csv","queries.json","draw.json","aps_codes.csv")]+
           [ROOT/k for k in ("paper_eval/tempering.py","scripts/validate.py","scripts/validation_draw.py",
                              "scripts/validation_stats.py","docs/calibration-protocol.zh.md",
                              "data/matched/outcomes.csv","results/matched/lock.json")])
    hashes={str(f.relative_to(ROOT)):file_hash(f) for f in files}
    dest=REPORT/"lock.json"
    if new:
        save(dest,hashes)
    else:
        assert json.loads(dest.read_text())==hashes
    print("2026 lock",file_hash(dest))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["read","rate","queries","predict","replay","reveal","verify"])
    p.add_argument("work",nargs="?",type=Path)
    p.add_argument("indices",nargs="*",type=int)
    p.add_argument("--more",action="store_true")
    p.add_argument("--sheet",type=Path)
    p.add_argument("--publish",action="store_true")
    a=p.parse_args()
    ids=list(rows(VALID/"blind_ids.csv"))
    if a.action=="read":
        for n in a.indices:
            selected=card(a.work,ids[n-1]["blind"],a.more)
            print(n," ".join(f"[{i}]{s}" for i,s in selected) or "unavailable")
    if a.action=="rate":
        seen={}
        for line in a.sheet.read_text().splitlines():
            if line.strip():
                n,r=parse(line,ids,a.work)
                assert n not in seen
                seen[n]=r
        missing=sorted(set(range(1,len(ids)+1))-set(seen))
        print("reviewed",len(seen),"missing",len(missing),missing[:6])
        if a.publish:
            assert not missing
            write(VALID/"ratings.csv",[seen[n] for n in sorted(seen)])
    if a.action=="queries":
        queries(a.work)
    if a.action=="predict":
        if (REPORT/"lock.json").exists():
            raise ValueError("Already frozen")
        predict(REPORT)
        verify(True)
    if a.action=="replay":
        verify()
        with TemporaryDirectory() as root:
            predict(Path(root))
            assert file_hash(Path(root)/"predictions.json")==file_hash(REPORT/"predictions.json")
        print("Identical 2026 predictions")
    if a.action=="reveal":
        verify()
        write(VALID/"outcomes.csv",key(a.work))
        write(VALID/"cells.csv",rows(a.work/"cells.csv"))
    if a.action=="verify":
        verify()


if __name__=="__main__":
    main()

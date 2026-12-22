"""Second-round reading and sealed forecasts. Does not re-fit any score weights."""
import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from paper_eval.catalog import DATA, ROOT, RESULTS, rows, write, file_hash, field
from paper_eval.matched import (OUT, PATH, POOLS, PHYS, classify, journal_scores, tokens)
from paper_eval.model import add_scores, adjusted
from scripts.cards import select
from scripts.ratings import parse
from scripts.lock import save,lock


def view(work,idx,more):
    mask=list(rows(PATH/"blind_ids.csv"))
    for n in idx:
        blind=mask[n-1]["blind"]
        f=work/"pdf"/(blind+".txt")
        if f.exists():
            print(n," ".join(f"[{p}]{s}" for p,s in select(f.read_text(),more)))
        else:
            print(n,"unavailable")


def rate(work,sheet,publish):
    ids=list(rows(PATH/"blind_ids.csv"))
    a={}
    for line in sheet.read_text().splitlines():
        if line.strip():
            n,r=parse(line,ids,work)
            if n in a:
                raise ValueError(n)
            a[n]=r
    missing=sorted(set(range(1,len(ids)+1))-set(a))
    print("Scored or excluded",len(a),"remaining",len(missing),missing[:6])
    if publish:
        if missing:
            raise ValueError("incomplete")
        write(PATH/"ratings.csv",[a[i] for i in sorted(a)])


def with_key(work):
    meta=json.loads((PATH/"draw.json").read_text())
    if meta["key"]!=file_hash(work/"key.csv") or meta["cells"]!=file_hash(work/"cells.csv"):
        raise ValueError("second sample changed")
    return list(rows(work/"key.csv"))


def make_queries(work):
    labels=with_key(work)
    inputs=[]
    topic=json.loads((OUT/"topics.json").read_text())
    for r in labels:
        b,c=r["blind"],r["category"]
        txt=work/"pdf"/(b+".txt")
        text=" ".join(s for p,s in select(txt.read_text())) if txt.exists() else ""
        # Unordered vocabulary counts only. No abstract or source sentences released.
        words=Counter(w for w in tokens(text) if w in topic[c]["terms"])
        inputs.append(dict(blind=b,category=c,words=words))
    save(PATH/"queries.json",inputs)


def predict(out):
    ids=list(rows(PATH/"blind_ids.csv"))
    queries=json.loads((PATH/"queries.json").read_text())
    assert [r["blind"] for r in ids]==[r["blind"] for r in queries]
    ratings={r["blind"]: r for r in rows(PATH/"ratings.csv")}
    first={r["blind"]:r for r in rows(DATA/"ratings.csv")}
    train=[add_scores({**r,**first[r["blind"]]}) for r in rows(DATA/"train.csv") if first[r["blind"]]["S"]]
    assert not set(first) & set(ratings)
    priors=json.loads((RESULTS/"fit.json").read_text())
    fit=journal_scores(train,priors)
    save(out/"fit.json",fit)
    topic=json.loads((OUT/"topics.json").read_text())
    data=[]
    for r in queries:
        assert set(r)=={"blind","category","words"}
        b,c=r["blind"],r["category"]
        a=ratings[b]
        if a["S"]:
            q=add_scores(a)["q2"]
            x=adjusted(q,field(c),fit["offsets"])
            ps=classify(c,r["words"],x,fit,topic)
        else:
            q=x=None
            ps={k:{j:0.25 for j in POOLS[c]} for k in ("topic","score","joint")}
        data.append(dict(blind=b,category=c,q=q,adjusted=x,words=sum(r["words"].values()),p=ps))
    save(out/"predictions.json",data)


def freeze(check):
    lock(True)
    files=([OUT/n for n in ("fit.json","predictions.json","topics.json")]+
           [PATH/n for n in ("aps_codes.csv","draw.json","ratings.csv","blind_ids.csv","queries.json")]+
           [ROOT/n for n in ("paper_eval/matched.py","scripts/match.py","scripts/matched_data.py",
                             "scripts/matched_stats.py","docs/matched-protocol.zh.md","results/lock.json")])
    hashes={str(f.relative_to(ROOT)):file_hash(f) for f in files}
    seal=OUT/"lock.json"
    if check:
        if json.loads(seal.read_text())!=hashes:
            raise ValueError("2025 lock has changed")
    else:
        save(seal,hashes)
    print("2025 lock",file_hash(seal))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["read","rate","queries","predict","reveal","verify","replay"])
    p.add_argument("work",type=Path,nargs="?")
    p.add_argument("idx",type=int,nargs="*")
    p.add_argument("--more",action="store_true")
    p.add_argument("--publish",action="store_true")
    p.add_argument("--sheet",type=Path)
    a=p.parse_args()
    if a.action=="read":
        view(a.work,a.idx,a.more)
    elif a.action=="rate":
        rate(a.work,a.sheet,a.publish)
    elif a.action=="queries":
        make_queries(a.work)
    elif a.action=="predict":
        if (OUT/"lock.json").exists():
            raise ValueError("already locked")
        predict(OUT)
        freeze(False)
    elif a.action=="reveal":
        freeze(True)
        labels=with_key(a.work)
        write(PATH/"outcomes.csv",labels)
        write(PATH/"cells.csv",rows(a.work/"cells.csv"))
    elif a.action=="verify":
        freeze(True)
    elif a.action=="replay":
        freeze(True)
        with TemporaryDirectory() as x:
            predict(Path(x))
            for n in ("predictions.json","fit.json"):
                if file_hash(OUT/n)!=file_hash(Path(x)/n):
                    raise ValueError(n)
            print("Identical 2025 predictions")


if __name__=="__main__":
    main()

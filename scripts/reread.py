"""Additional same-reviewer repeat with independent masked order."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
from paper_eval.catalog import DATA,RESULTS,rows,write,h,file_hash
from paper_eval.score import panel,LEAVES
from scripts.cards import select
from scripts.ratings import parse


def order():
    return sorted(rows(DATA/"blind_ids.csv"),key=lambda r:h("repeat-v2",r["blind"]))[:60]


def record(w,source):
    ids=order()
    values={}
    for line in source.read_text().splitlines():
        if line.strip():
            n,r=parse(line,ids,w)
            if n in values:
                raise ValueError(n)
            values[n]=r
    print("Reread",len(values),"of 60")
    if len(values)==60:
        write(DATA/"repeat.csv", (values[n] for n in range(1,61)))


def summary():
    a={r["blind"]:r for r in rows(DATA/"ratings.csv")}
    second=list(rows(DATA/"repeat.csv"))
    assert [r["blind"] for r in second]==[v["blind"] for v in order()]
    paired=[(a[r["blind"]],r) for r in second if r["S"] and a[r["blind"]]["S"]]
    def q(r):
        return panel({k:int(r[k]) for k in LEAVES})
    x,y=np.array([[q(u),q(v)] for u,v in paired]).T
    d=y-x
    change={k:float(np.mean([abs(int(u[k])-int(v[k])) for u,v in paired])) for k in LEAVES}
    info=dict(selected=len(second),n=len(paired),bias=np.mean(d),median_absolute=np.median(abs(d)),
              p90_absolute=np.quantile(abs(d),.9),rmse=np.sqrt(np.mean(d*d)),
              correlation=np.corrcoef(x,y)[0,1],mae=change,
              same_task=sum(u["task"]==v["task"] for u,v in paired))
    (RESULTS/"repeat.json").write_text(json.dumps(info,indent=2,allow_nan=False)+"\n")
    print(info)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("indices",type=int,nargs="*")
    p.add_argument("--sheet",type=Path)
    p.add_argument("--summary",action="store_true")
    p.add_argument("--more",action="store_true")
    a=p.parse_args()
    if a.summary:
        summary()
    elif a.sheet:
        record(a.work,a.sheet)
    else:
        for n in a.indices:
            b=order()[n-1]["blind"]
            path=a.work/"pdf"/(b+".txt")
            cards=select(path.read_text(),a.more) if path.exists() else []
            print(n," ".join(f"[{i}]{s}" for i,s in cards))

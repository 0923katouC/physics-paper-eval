"""Convert submitted grades, validate precommitted inputs, and lock forecasts before disclosure."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import json

from paper_eval.catalog import ROOT,rows,write,file_hash
from paper_eval.score import LEAVES,panel
from paired.model import logistic,chance,journal_given_category,journal_probs
from paired.prompt import OLD,NEW
from paired.freeze import safe_csv
from levels.design import DATA,OUT,HERE,ROOMS,ARMS,DRAFT,key,SCORES,save
from levels.packets import order,alias

VERSIONS={"old":"v1","new":"v2","level":"v1"}


def convert(arm,v):
    if len(v)!=7 or any(type(x)!=int or x<0 or x>(6 if arm=="level" else 100) for x in v):
        raise ValueError("Invalid scores or levels")
    return [SCORES[k] for k in v] if arm=="level" else list(v)


def record(root):
    cards={r["blind"]:r for r in rows(DATA/"packets.csv")}
    scripts={r["arm"]:r for r in rows(DATA/"inputs.csv")}
    rec=[]
    meta={}
    for arm,g,ref in zip(ARMS,ROOMS,[OLD,NEW,file_hash(DRAFT)],strict=True):
        d=root/g
        assert file_hash(d/"cards.jsonl")==scripts[arm]["input_sha256"]
        assert file_hash(d/"rubric.txt")==scripts[arm]["prompt_sha256"]==ref
        assert file_hash(d/"guide.md")==scripts[arm]["guide_sha256"]
        assert file_hash(d/"read.py")==scripts[arm]["worksheet_sha256"]
        got=(d/"reviews.jsonl").read_text(encoding="utf8").splitlines()
        assert len(got)==len(cards)==720
        for i,(line,b) in enumerate(zip(got,order(arm,cards),strict=True),1):
            r=json.loads(line)
            assert r["n"]==i and r["alias"]==alias(arm,b)
            assert r["task"] in ("T","M","O","E","N","D","X") and r["flag"] in ("-","R","L")
            ok=r["task"]!="X"
            if ok:
                assert r["refs"] and cards[b]["eligible"]=="1"
                numbers=convert(arm,r["values"])
            else:
                assert not r["refs"] and not r["values"]
                numbers=[""]*7
            pg=cards[b]["pages"].split(",")
            assert all(1<=n<=len(pg) for n in r["refs"])
            pages=sorted({int(pg[n-1]) for n in r["refs"]})
            note=r["note"].strip()
            assert len(note)>=8 and not any(t in note for t in ["@","/Users/","http://","https://"])
            assert note[0] not in ("=","+","-","@")
            rec.append(dict(arm=arm,blind=b,alias=r["alias"],order=i,task=r["task"],
                            levels=",".join(map(str,r["values"])) if arm=="level" else "",
                            **dict(zip(LEAVES,numbers)),refs=",".join(map(str,r["refs"])),
                            pages=",".join(map(str,pages)),flag="" if r["flag"]=="-" else r["flag"],
                            evidence=note))
        meta[arm]=file_hash(d/"reviews.jsonl")
    safe_csv(DATA/"ratings.csv",rec)
    save(DATA/"review.json",dict(worksheets=meta,ratings=file_hash(DATA/"ratings.csv")))
    print("All three ratings",len(rec),meta)


def raw_scores(r):
    if not r["S"]:return None
    x=[int(r[k]) for k in LEAVES]
    if r["arm"]=="level":
        assert x==convert("level",list(map(int,r["levels"].split(","))))
    else:
        assert not r["levels"]
    return x


def q(r):
    x=raw_scores(r)
    return panel(dict(zip(LEAVES,x)),VERSIONS[r["arm"]]) if x is not None else None


def split(work):
    assert file_hash(DATA/"ratings.csv")==json.loads((DATA/"review.json").read_text())["ratings"]
    data=key(work)
    safe_csv(DATA/"training.csv",[r for r in data if r["split"]=="fit"])
    safe_csv(DATA/"queries.csv",[{k:r[k] for k in ("blind","category","field")} for r in data if r["split"]=="holdout"])


def compute(folder):
    folder.mkdir(exist_ok=True,parents=True)
    ratings={(r["blind"],r["arm"]):r for r in rows(DATA/"ratings.csv")}
    train=list(rows(DATA/"training.csv"))
    queries=list(rows(DATA/"queries.csv"))
    assert len(ratings)==2160 and len(train)==240 and len(queries)==480
    assert all(r["year"]=="2020" and r["split"]=="fit" for r in train)
    assert all(set(r)=={"blind","category","field"} for r in queries)
    assert not {r["blind"] for r in train}&{r["blind"] for r in queries}
    probs=journal_given_category(train)
    params={}
    pred={r["blind"]:dict(blind=r["blind"],models={}) for r in queries}
    table=[]
    for a in ARMS:
        cal=[(r,ratings[r["blind"],a]) for r in train if ratings[r["blind"],a]["S"]]
        y=[int(r["position"]!="C") for r,_ in cal]
        value=[q(item) for _,item in cal]
        model=dict(score=logistic(value,y),reference=sorted(value),
                   slope=logistic([raw_scores(item) for _,item in cal],y,8),journal_given_category=probs)
        params[a]=model
        for u in queries:
            b=u["blind"]
            source=ratings[b,a]
            raw=q(source)
            p=chance(model["score"],raw)
            s=chance(model["slope"],raw_scores(source))
            item=dict(q=raw,p=p,learned=s,prob=journal_probs(model,u["category"],p))
            pred[b]["models"][a]=item
            table.append(dict(blind=b,arm=a,q=raw,p_AB=p,p_learned=s))
    save(folder/"models.json",params)
    save(folder/"predictions.json",list(pred.values()))
    write(folder/"summary.csv",table)


def signature():
    paths=([HERE/s for s in ("design.py","packets.py","lock.py","analyze.py")]+
           [DATA/s for s in ("masked.csv","draw.json","packets.csv","inputs.csv","review.json",
                             "ratings.csv","training.csv","queries.csv")]+
           [ROOT/s for s in ("docs/levels-protocol.zh.md","paired/design.csv","paired/evidence.py","paired/prompt.py",
                             "paired/reading-instructions.zh.md","paired/worksheet.py","paired/model.py","paired/statistics.py",
                             "paired/draw.py","paired/diagnostics.py","paired/journals.py","paper_eval/score.py",
                             "paper_eval/rubric.json","scripts/cards.py","prompts/physics-paper-eval-v2.1.txt",
                             "prompts/paired/original-public.zh.txt","prompts/paired/evidence-anchors.zh.txt",
                             "prompts/paired/ordinal-innovation.zh.md","prompts/paired/ordinal-uses.zh.md")]+
           [DRAFT]+[OUT/s for s in ("models.json","predictions.json","summary.csv")])
    return {str(p.relative_to(ROOT)):file_hash(p) for p in paths}


def verify():
    dest=OUT/"lock.json"
    assert json.loads(dest.read_text())==signature()
    print("2022 test lock",file_hash(dest))


def seal():
    if (OUT/"lock.json").exists():raise ValueError("A lock already exists. Use replay.")
    compute(OUT)
    save(OUT/"lock.json",signature())
    verify()


def replay():
    verify()
    with TemporaryDirectory() as td:
        target=Path(td)
        compute(target)
        for f in ("predictions.json","models.json","summary.csv"):
            assert file_hash(target/f)==file_hash(OUT/f)
    print("Identical numeric replay for the grade-first test")


def reveal(work):
    verify()
    safe_csv(DATA/"outcomes.csv",[r for r in key(work) if r["split"]=="holdout"])
    safe_csv(DATA/"cells.csv",rows(work/"cells.csv"))
    safe_csv(DATA/"date_check.csv",rows(work/"date_check.csv"))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=["record","split","predict","verify","replay","reveal"])
    p.add_argument("path",type=Path,nargs="?")
    a=p.parse_args()
    if a.stage in ("record","split","reveal"):
        {"record":record,"split":split,"reveal":reveal}[a.stage](a.path)
    else:
        {"predict":seal,"verify":verify,"replay":replay}[a.stage]()

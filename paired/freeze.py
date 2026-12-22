"""Stage the time split, fit and freeze forecasts, then release test labels."""
import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from paired.draw import TABLE, OUT, ROOT, HERE, checked, save, engines
from paired.model import softmax, train_predict
from paper_eval.catalog import RESULTS, file_hash, rows, write
from paper_eval.matched import tokens, logits
from paired.prompt import ANCHOR, PUBLISHED, ORIGINAL
from paired.review_audit import validate_reviews


def safe_csv(path,data):
    if not path.exists():
        write(path,data)
        return
    with TemporaryDirectory() as t:
        tmp=Path(t)/"table.csv"
        write(tmp,data)
        if tmp.read_bytes()!=path.read_bytes():raise ValueError(f"Changed table {path.name}")


def signature(engine):
    files=([TABLE/n for n in ["readers.json","inputs.csv","masked.csv","packets.csv","draw.json","training.csv","queries.csv","topic_counts.json",
                               engine+"_ratings.csv",engine+"_review.json"]]+
           [HERE/n for n in ["draw.py","design.csv","reading-instructions.zh.md","evidence.py","readers.py","worksheet.py","model.py",
                              "freeze.py","review_audit.py","prompt.py","statistics.py","analyze.py",
                              "diagnostics.py","journals.py","quality.py"]]+
           [ROOT/p for p in ["docs/paired-protocol.zh.md","docs/paired-readers.zh.md","docs/paired-replication.zh.md","data/journals.tsv",
                             "paper_eval/score.py","paper_eval/rubric.json","paper_eval/catalog.py",
                             "paper_eval/matched.py","results/matched/topics.json","scripts/cards.py"]]+
           [ORIGINAL,ANCHOR,PUBLISHED]+
           [OUT/engine/n for n in ("models.json","predictions.json","summary.csv")])
    if engine=="mlx":
        files.extend([HERE/"local.py",HERE/"local-model.json"])
    return {str(k.relative_to(ROOT)):file_hash(k) for k in files}


def split(engine,work,pack):
    validate_reviews(engine)
    key=checked(work)
    train=[r for r in key if r["split"]=="fit"]
    test=[{n:r[n] for n in ("blind","category","panel","field","long_form")}
          for r in key if r["split"]=="holdout"]
    assert len(train)==312 and len(test)==624
    safe_csv(TABLE/"training.csv",train)
    safe_csv(TABLE/"queries.csv",test)
    counts={}
    topics=json.loads((RESULTS/"matched/topics.json").read_text())
    hashes={r["code"]:r["sha256_packet"] for r in rows(TABLE/"packets.csv")}
    for r in test:
        if r["panel"]!="scope":continue
        code=r["blind"]
        path=pack/(code+".json")
        assert file_hash(path)==hashes[code]
        t=json.loads(path.read_text(encoding="utf8"))
        terms=topics[r["category"]]["terms"]
        counts[code]=dict(Counter(word for word in tokens(" ".join(t["items"])) if word in terms))
    dest=TABLE/"topic_counts.json"
    if dest.exists():
        if json.loads(dest.read_text())!=counts: raise ValueError("Topic counts changed")
    else:
        save(dest,counts)
    print("Calibration labels",len(train),"unlabelled queries",len(test),"scope features",len(counts))


def compute(engine,out):
    validate_reviews(engine)
    out.mkdir(parents=True,exist_ok=True)
    topics=json.loads((RESULTS/"matched/topics.json").read_text())
    counts=json.loads((TABLE/"topic_counts.json").read_text())
    train=list(rows(TABLE/"training.csv"))
    test=list(rows(TABLE/"queries.csv"))
    table=list(rows(TABLE/(engine+"_ratings.csv")))
    models,pred=train_predict(table,train,test)
    summary=[]
    for r,u in zip(test,pred,strict=True):
        b=r["blind"]
        assert b==u["blind"]
        if r["panel"]=="scope":
            names=set(next(iter(u["models"].values()))["prob"])
            raw=logits(counts[b],topics[r["category"]])
            u["topic"]=softmax({j:raw[j] for j in sorted(names)})
        for arm,item in u["models"].items():
            j=sorted(item["prob"],key=lambda k:(-item["prob"][k],k))[0]
            summary.append(dict(blind=b,panel=r["panel"],arm=arm,q=item["q"],p_AB=item.get("p"),
                                p_learned=item.get("learned"),first=j,p_first=item["prob"][j]))
    save(out/"models.json",models)
    save(out/"predictions.json",pred)
    write(out/"summary.csv",summary)


def verify(engine):
    lock=OUT/engine/"lock.json"
    locked=json.loads(lock.read_text())
    hashes=signature(engine)
    if hashes!=locked:
        raise ValueError([k for k,v in hashes.items() if locked.get(k)!=v])
    print(engine,"prediction lock",file_hash(lock))


def seal(engine):
    folder=OUT/engine
    if (folder/"lock.json").exists(): raise FileExistsError("Use replay for a sealed set")
    compute(engine,folder)
    save(folder/"lock.json",signature(engine))
    verify(engine)


def replay(engine):
    verify(engine)
    with TemporaryDirectory() as name:
        path=Path(name)
        compute(engine,path)
        for item in ("models.json","summary.csv","predictions.json"):
            if file_hash(path/item)!=file_hash(OUT/engine/item):raise ValueError(item+" differs")
        print("Identical parameters, binary, exact-venue and same-tier forecasts",engine)


def reveal(work):
    for e in engines():
        verify(e)
    key=checked(work)
    safe_csv(TABLE/"outcomes.csv",(r for r in key if r["split"]=="holdout"))
    safe_csv(TABLE/"cells.csv",rows(work/"cells.csv"))
    safe_csv(TABLE/"date_check.csv",rows(work/"date_check.csv"))
    print("Released 480 group tests, 144 same-tier comparisons, 24 paired reading-depth checks")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=["split","predict","verify","replay","reveal"])
    p.add_argument("--engine",choices=["codex","repeat","mlx"],default="codex")
    p.add_argument("--work",type=Path)
    p.add_argument("--pack",type=Path)
    a=p.parse_args()
    if a.stage=="split":split(a.engine,a.work,a.pack)
    elif a.stage=="predict":seal(a.engine)
    elif a.stage=="verify":verify(a.engine)
    elif a.stage=="replay":replay(a.engine)
    else:reveal(a.work)

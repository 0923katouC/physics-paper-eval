"""Reveal train labels, make predictions, or check a sealed prediction set.

The prediction path only depends on the public ratings, training labels,
unlabelled input categories, and historical counts. No key is loaded by predict.
"""
import argparse
import json
from pathlib import Path

from paper_eval.catalog import DATA, RESULTS, ROOT, rows, file_hash, field, write
from paper_eval.model import (ARMS, add_scores, adjusted, class_prob, fit,
                              pair_predict, predict, rank)


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True,
                               indent=2, allow_nan=False)+"\n",encoding="utf8")


def split(work):
    key=work/"key.csv"
    if file_hash(key)!=json.loads((DATA/"draw_hashes.json").read_text())["key.csv"]:
        raise ValueError("draw changed")
    seed={r["blind"]:r for r in rows(DATA/"ratings.csv")}
    catalog=list(rows(key))
    if set(seed)!=set(r["blind"] for r in catalog) or len(seed)!=len(catalog):
        raise ValueError("unmatched ratings")
    write(DATA/"train.csv", (r for r in catalog if r["split"]=="train"))
    write(DATA/"queries.csv", ({k:r[k] for k in ["blind","split","category","field"]}
                               for r in catalog if r["split"]!="train"))
    write(DATA/"prior.csv", (r for r in rows(DATA/"frame_counts.csv") if int(r["year"])<=2022))


def frozen_files():
    return [DATA/s for s in ("draw_hashes.json","ratings.csv","train.csv","queries.csv","prior.csv",
                              "blind_ids.csv","journals.tsv","frame.json","repeat.csv","frame_counts.csv")] + [
        ROOT/s for s in ("paper_eval/score.py","paper_eval/catalog.py","paper_eval/model.py",
                         "paper_eval/rubric.json","scripts/lock.py","scripts/build_frame.py",
                         "scripts/cards.py","scripts/ratings.py","prompts/blind.zh.md",
                         "prompts/physics-review.zh.md","docs/protocol.zh.md","docs/addendum.zh.md",
                         "scripts/evaluate.py","scripts/robustness.py","scripts/audit.py",
                         "scripts/reread.py","scripts/fetch.py")] + [
        RESULTS/s for s in ("fit.json","predictions.jsonl","predictions.csv")]


def lock(check=False):
    facts={str(p.relative_to(ROOT)):file_hash(p) for p in frozen_files()}
    archive=RESULTS/"lock.json"
    if check:
        old=json.loads(archive.read_text())
        if old!=facts:
            raise ValueError(f"Changed files: {[k for k in facts if old.get(k)!=facts[k]]}")
    else:
        save(archive,facts)
    print("SHA-256",file_hash(archive))


def compute(dest):
    dest.mkdir(exist_ok=True,parents=True)
    scores={r["blind"]:r for r in rows(DATA/"ratings.csv")}
    train=[{**r, **scores[r["blind"]]} for r in rows(DATA/"train.csv")]
    queries=list(rows(DATA/"queries.csv"))
    assert set(queries[0])=={"blind","split","category","field"}
    tr={r["blind"] for r in train}
    te={r["blind"] for r in queries}
    if tr & te or tr | te != set(scores) or len(tr)+len(te)!=len(train)+len(queries):
        raise ValueError("non-disjoint partitions")
    model=fit(train,rows(DATA/"prior.csv"))
    save(dest/"fit.json",model)
    compact=[]
    with (dest/"predictions.jsonl").open("w",encoding="utf8") as f:
        for r in queries:
            b=r["blind"]
            if r["field"]!=field(r["category"]) or r["split"] not in ("test","open"):
                raise ValueError(b)
            item=scores[b]
            rec=dict(r,scored=bool(item["S"]))
            if item["S"]:
                v=add_scores(item)
                q1,q2=v["q1"],v["q2"]
                z=adjusted(q2,r["field"],model["ll"]["norm"]["offsets"])
                pair={m:pair_predict(model,m,z) for m in model["pairs"]}
            else:
                q1=q2=z=None
                pair={}
            probs={arm:predict(model,r["category"], q1 if arm.startswith("old") else q2,
                               population=r["split"]=="open",arm=arm,items=item) for arm in ARMS}
            prob=probs["norm"]
            cls=class_prob(prob)
            best=rank({k:x for k,x in prob.items() if k!="OTHER"})
            compact.append(dict(rec,q1=q1,q2=q2,q_adj=z,p_A=cls["A"],p_B=cls["B"],p_C=cls["C"],
                                p_other=prob.get("OTHER",0),first=best[0],p_first=prob[best[0]],
                                second=best[1],third=best[2]))
            rec.update(q1=q1,q2=q2,q_adj=z,probs=probs,pairs=pair)
            f.write(json.dumps(rec,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
    write(dest/"predictions.csv",compact)


def reveal(work):
    lock(True)
    if file_hash(work/"key.csv")!=json.loads((DATA/"draw_hashes.json").read_text())["key.csv"]:
        raise ValueError("invalid key")
    write(DATA/"outcomes.csv",(r for r in rows(work/"key.csv") if r["split"]!="train"))
    if file_hash(work/"cells.csv")!=json.loads((DATA/"draw_hashes.json").read_text())["cells.csv"]:
        raise ValueError("changed cells")
    write(DATA/"cells.csv",rows(work/"cells.csv"))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("split","predict","reveal","verify","replay"))
    p.add_argument("work",nargs="?",type=Path)
    a=p.parse_args()
    if a.action=="split":
        split(a.work)
    elif a.action=="predict":
        if (RESULTS/"lock.json").exists():
            raise SystemExit("Already sealed. Use replay with a separate destination.")
        compute(RESULTS)
        lock()
    elif a.action=="reveal":
        reveal(a.work)
    elif a.action=="verify":
        lock(True)
    else:
        lock(True)
        if not a.work or a.work.resolve()==RESULTS:
            raise ValueError("a separate directory is required")
        compute(a.work)
        for s in ("fit.json","predictions.jsonl","predictions.csv"):
            if file_hash(a.work/s)!=file_hash(RESULTS/s):
                raise ValueError(f"replay mismatch: {s}")
        print("Identical model and predictions")

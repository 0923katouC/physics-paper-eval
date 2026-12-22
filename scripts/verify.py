"""Check coverage, leakage boundaries, source hashes, page references and published tables."""
from argparse import ArgumentParser
from collections import Counter
from math import fsum, isclose
from pathlib import Path
import json
from tempfile import TemporaryDirectory

from paper_eval.catalog import DATA, RESULTS, JOURNALS, rows, write, file_hash, identify, field
from paper_eval.score import LEAVES,panel
from scripts.lock import lock
from scripts.reread import order


def audit_ratings(raw=None):
    expected=[r["blind"] for r in rows(DATA/"blind_ids.csv")]
    for name, ids in [("ratings",expected),("repeat",[r["blind"] for r in order()])]:
        sample=list(rows(DATA/f"{name}.csv"))
        assert [r["blind"] for r in sample]==ids
        assert len(set(ids))==len(ids)
        count,located=0,0
        for r in sample:
            assert len(r["evidence"])>=4 and r["flag"] in ("","L","R")
            if not r["S"]:
                assert not any(r[k] for k in LEAVES) and r["task"]=="弃评"
                continue
            count+=1
            assert len(r["pdf_sha256"])==64
            assert 0<=panel({k:int(r[k]) for k in LEAVES})<=100
            pages=[int(i) for i in r["pages"].split(",")]
            assert min(pages)>=1 and max(pages)>1, r["blind"]
            if raw:
                root=raw/"pdf"
                b=r["blind"]
                if r["pdf_sha256"]!=file_hash(root/(b+".pdf")):
                    raise ValueError(f"Local PDF changed: {b}")
                body=(root/(b+".txt")).read_text().split("\f")
                assert max(pages)<=len(body)
                assert all(body[p-1].strip() for p in pages),b
                located+=1
        print(name,"drawn",len(ids),"scored",count,"abstained",len(ids)-count,"local PDF checks",located)


def audit_links():
    lock(check=True)
    train=list(rows(DATA/"train.csv"))
    answers=list(rows(DATA/"outcomes.csv"))
    full=train+answers
    for k in ("blind","id","doi"):
        assert len(set(r[k] for r in full))==len(full),k
    assert all(identify(r["doi"])==r["journal"] and r["field"]==field(r["category"]) for r in full)
    assert all(r["year"] in ("2021","2022") and r["split"]=="train" for r in train)
    assert all(r["year"]=="2024" and r["split"] in ("test","open") for r in answers)
    assert all(int(r["year"])<=2022 for r in rows(DATA/"prior.csv"))
    assert set(r["blind"] for r in full)==set(r["blind"] for r in rows(DATA/"ratings.csv"))
    pred=list(map(json.loads,(RESULTS/"predictions.jsonl").read_text().splitlines()))
    assert [r["blind"] for r in pred]==[r["blind"] for r in answers]
    for r,q in zip(answers,pred):
        assert "journal" not in q and "doi" not in q and "id" not in q
        assert all(q[k]==r[k] for k in ["category","split","field"])
        for p in q["probs"].values():
            assert set(p)==set(JOURNALS+["OTHER"] if r["split"]=="open" else JOURNALS)
            assert all(0<=x<=1 for x in p.values())
            assert isclose(fsum(p.values()),1,abs_tol=1e-12)
        assert all(isclose(fsum(p.values()),1,abs_tol=1e-12) for p in q["pairs"].values())
    with TemporaryDirectory() as directory:
        file=Path(directory)/"key.csv"
        write(file,sorted(full,key=lambda r:r["blind"]))
        hashes=json.loads((DATA/"draw_hashes.json").read_text())
        assert file_hash(file)==hashes["key.csv"]
        assert file_hash(DATA/"cells.csv")==hashes["cells.csv"]
    print("Matched sealed draw, cohorts and predictions",dict(Counter(r["split"] for r in full)))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--work",type=Path)
    p.add_argument("--ratings-only",action="store_true")
    args=p.parse_args()
    audit_ratings(args.work)
    if not args.ratings_only:
        audit_links()

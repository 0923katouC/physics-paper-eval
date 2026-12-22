"""Validate the arithmetic boundary without exposing venue labels to the readers."""
from collections import Counter
import json
import re

from paper_eval.catalog import file_hash, rows
from paper_eval.score import LEAVES
from paired.draw import BATCHES, TABLE
from paired.prompt import OLD, NEW, ANCHOR
from paired.readers import sequence, anonymous


def validate_reviews(engine):
    report=json.loads((TABLE/(engine+"_review.json")).read_text())
    source=TABLE/(engine+"_ratings.csv")
    if file_hash(source)!=report["sha256"]:
        raise ValueError("Corrupt grading export")
    packets={r["code"]:r for r in rows(TABLE/"packets.csv")}
    blind={r["blind"] for r in rows(TABLE/"masked.csv")}
    assert len(blind)==936 and len(packets)==960
    assert [r["blind"] for r in packets.values() if r["long_form"]=="0"]==sorted(blind)
    assert len({r["sha256_pdf"] for r in packets.values() if r["sha256_pdf"]})==sum(
        bool(r["sha256_pdf"]) and r["long_form"]=="0" for r in packets.values())
    denom=Counter()
    distinct=set()
    ordinal={arm:sequence(engine+"-"+arm,list(packets)) for arm in BATCHES}
    fixed={r["arm"]:r for r in rows(TABLE/"inputs.csv") if r["reader"]==engine}
    for arm,expected in zip(BATCHES,(OLD,NEW,file_hash(ANCHOR)),strict=True):
        assert expected==report["arms"][arm]["prompt_sha256"]==fixed[arm]["rubric_sha256"]
        assert report["arms"][arm]["input_sha256"]==fixed[arm]["material_sha256"]
        assert report["arms"][arm]["n"]==int(fixed[arm]["n"])==960
    for r in rows(source):
        assert r["reader"]==engine
        arm,code=r["arm"],r["code"]
        assert (arm,code) not in distinct
        distinct.add((arm,code))
        assert packets[code]["blind"] in blind
        assert ordinal[arm][int(r["order"])-1]==code
        assert r["alias"]==anonymous(engine+"-"+arm,code)
        assert r["flag"] in ("","R","L")
        assert len(r["evidence"].strip())>=8 and not re.search(r"(?i)(?:@|https?://|/Users/|/private/tmp)",r["evidence"])
        if r["task"]=="X":
            assert not r["pages"] and not r["refs"] and not any(r[k] for k in LEAVES)
        else:
            assert packets[code]["eligible"]=="1"
            assert all(0<=int(r[k])<=100 for k in LEAVES)
            assert r["task"] in ("T","M","N","E","D","O")
            ref=[int(n) for n in r["refs"].split(",")]
            pages=packets[code]["pages"].split(",")
            assert all(1<=n<=len(pages) for n in ref)
            assert sorted({int(pages[n-1]) for n in ref})==[int(p) for p in r["pages"].split(",")]
        denom[arm]+=1
    assert dict(denom)=={arm:960 for arm in BATCHES}
    return denom

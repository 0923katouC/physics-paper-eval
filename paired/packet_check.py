"""Inspect packet equivalence and page references without any venue information."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from statistics import median
from paired.draw import BATCHES,TABLE
from paired.readers import folders,anonymous,sequence
from paired.prompt import OLD,NEW,ANCHOR
from paired.evidence import BLOCK,JOURNAL
from paper_eval.catalog import rows,file_hash


def check(pack,work=None):
    packets=json.loads((pack/"index.json").read_text())
    manifest=list(rows(TABLE/"packets.csv"))
    assert len(packets)==len(manifest)==960
    main=[r for r in manifest if r["long_form"]=="0"]
    assert len(main)==936 and len(set(r["blind"] for r in main))==936
    assert len({r["sha256_pdf"] for r in main if r["sha256_pdf"]})==sum(bool(r["sha256_pdf"]) for r in main)
    for r in manifest:
        k=r["code"]
        packet=pack/(k+".json")
        assert packets[k]==file_hash(packet)==r["sha256_packet"]
        d=json.loads(packet.read_text(encoding="utf8"))
        refs=[int(x) for x in r["pages"].split(",") if x]
        assert set(d)=={"items","eligible","year"}
        assert len(refs)==len(d["items"])==int(r["fragments"])
        assert int(d["eligible"])==int(r["eligible"])
        if d["eligible"]:
            assert max(refs)>1 and len(refs)>=4
        for t in d["items"]:
            if BLOCK.search(t) or JOURNAL.search(t) or re.search(r"\b(?:Science|Nature)\b|@|<\||\|>",t):
                raise ValueError(f"Inspect masked packet {k}")
        if work and r["sha256_pdf"]:
            stem=work/"pdf"/r["blind"]
            assert r["sha256_pdf"]==file_hash(stem.with_suffix(".pdf"))
            text=stem.with_suffix(".txt").read_text(encoding="utf8").split("\f")
            assert all(1<=n<=len(text) and text[n-1].strip() for n in refs)
    print("PDFs",len(main),"eligible",Counter(r["eligible"] for r in main),
          "short excerpts",Counter(r["fragments"] for r in main))
    for n in ("0","1"):
        lengths=[int(r["chars"]) for r in manifest if r["long_form"]==n]
        print("Characters, long form",n,min(lengths),median(lengths),max(lengths))


def same(pack,readers,engine):
    packets=json.loads((pack/"index.json").read_text())
    aliases=set()
    for side,group,stamp in zip(BATCHES,folders(engine),[OLD,NEW,file_hash(ANCHOR)],strict=True):
        d=readers/group
        assert file_hash(d/"rubric.txt")==stamp
        order=engine+"-"+side
        cards=[json.loads(s) for s in (d/"cards.jsonl").read_text(encoding="utf8").splitlines()]
        for code,card in zip(sequence(order,list(packets)),cards,strict=True):
            alias=card.pop("alias")
            assert alias not in aliases and alias==anonymous(order,code)
            aliases.add(alias)
            assert card==json.loads((pack/(code+".json")).read_text(encoding="utf8"))
        print(engine,group,len(cards),stamp[:10],"identical packets, independent order and IDs")
    assert len(aliases)==2880


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pack",type=Path)
    p.add_argument("--work",type=Path)
    p.add_argument("--readers",type=Path)
    p.add_argument("--engine",default="codex")
    a=p.parse_args()
    check(a.pack,a.work)
    if a.readers:same(a.pack,a.readers,a.engine)

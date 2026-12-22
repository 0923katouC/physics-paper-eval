"""Check the extra 2022 test's metadata only after the held-out answers are released."""
from pathlib import Path
import argparse
from html import unescape
from collections import Counter
from paper_eval.catalog import rows,write
from paper_eval.registration import registered
from scripts.audit import crossref,day
from levels.lock import verify
from levels.design import DATA


def run(work):
    verify()
    training=list(rows(DATA/"training.csv"))
    test=list(rows(DATA/"outcomes.csv"))
    first={r["blind"]:r for r in rows(DATA/"date_check.csv")}
    shared={r["blind"]:r for r in rows(DATA.parent/"paired/registration.csv")}
    table=[shared[r["blind"]] for r in training]
    info=crossref(test,work)
    f=DATA/"manual_doi.csv"
    overrides={r["id"]:r for r in rows(f)} if f.is_file() else {}
    for r in test:
        b=r["blind"]
        rec=first[b]
        d=r["doi"]
        if r["id"] in overrides:
            adj=overrides[r["id"]]
            assert adj["snapshot"]==d and adj["source"].startswith("https://")
            d=adj["verified"]
            if d not in info:info.update(crossref([dict(doi=d)],work))
        u=info.get(d,{})
        issns=sorted(u.get("ISSN",[]))
        j=registered(issns) if issns else ""
        ok=(j==r["journal"] and u.get("type")=="journal-article")
        online,pub=day(u,"published-online"),day(u,"published")
        early=bool(online and online>rec["first_date"] and (not pub or pub>rec["first_date"]))
        if not ok:print("Check",r["id"],r["doi"],r["journal"],j,u.get("type"))
        table.append(dict(blind=b,corrected_doi=d,verified=int(ok),registered=j,
            container=unescape(" | ".join(u.get("container-title",[]))),issn="|".join(issns),
            kind=u.get("type",""),published=pub,online=online,v1=rec["first_date"],page1=rec["page1"],
            online_later=int(early),source_clean=int(early and ok and rec["page1"]=="0"),
            queried=u.get("fetched_utc","")))
    assert len(table)==len({r["blind"] for r in table})==720
    write(DATA/"registration.csv",table)
    print("2022 verification",Counter(r["verified"] for r in table[240:]))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("work",type=Path)
    run(p.parse_args().work)

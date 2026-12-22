"""Only after both score sets and predictions are sealed, compare Crossref and the snapshot."""
import argparse
from collections import Counter
from pathlib import Path
from html import unescape

from paired.draw import TABLE, engines
from paired.freeze import verify
from paper_eval.catalog import rows, write
from paper_eval.registration import registered
from scripts.audit import crossref, day


def run(work):
    for actor in engines():
        verify(actor)
    if not (TABLE/"outcomes.csv").exists(): raise ValueError("Reveal the time holdout first")
    selected=list(rows(TABLE/"training.csv"))+list(rows(TABLE/"outcomes.csv"))
    book=crossref(selected,work)
    dates={r["blind"]:r for r in rows(TABLE/"date_check.csv")}
    fixes=TABLE/"manual_doi.csv"
    extra={r["id"]:r for r in rows(fixes)} if fixes.exists() else {}
    report=[]
    for r in selected:
        doi=r["doi"]
        if r["id"] in extra:
            fix=extra[r["id"]]
            assert fix["snapshot"]==doi and fix["source"].startswith("https://")
            doi=fix["verified"]
        item=book.get(doi,{})
        if doi!=r["doi"] and not item:
            item=crossref([{"doi":doi}],work).get(doi,{})
        issns=sorted(item.get("ISSN",[]))
        journal=registered(issns) if issns else ""
        name=unescape(" | ".join(item.get("container-title",[])))
        first=dates[r["blind"]]
        online=day(item,"published-online")
        publication=day(item,"published")
        article=item.get("type","")=="journal-article"
        early=bool(online and online>first["first_date"] and
                   (not publication or publication>first["first_date"]))
        ok=bool(journal==r["journal"] and article)
        report.append(dict(blind=r["blind"],corrected_doi=doi,verified=int(ok),
                           registered=journal,container=name,issn="|".join(issns),
                           kind=item.get("type",""),published=publication,online=online,
                           v1=first["first_date"],page1=first["page1"],online_later=int(early),
                           source_clean=int(early and ok and first["page1"]=="0"),
                           queried=item.get("fetched_utc","")))
    write(TABLE/"registration.csv",report)
    print("Registration",Counter(r["verified"] for r in report),
          "Earlier and unflagged on page one",sum(r["source_clean"] for r in report))
    for r,t in zip(selected,report):
        if not t["verified"]:
            print("Review",r["id"],r["doi"],r["journal"],t["registered"],t["kind"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("work",type=Path)
    run(p.parse_args().work)

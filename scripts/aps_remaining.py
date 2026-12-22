"""Exact lookup for eligible opaque APS IDs not returned by the prefix cursor."""
from pathlib import Path
import argparse
import re

from scripts.audit import request,day
from paper_eval.catalog import rows,write
from paper_eval.registration import registered


def main():
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    w=p.parse_args().work
    ids={r["doi"] for src in (w/"real/eligible.csv",w/"matched/candidate.csv") for r in rows(src)
         if re.fullmatch(r"10\.1103/[a-z0-9]{4}-[a-z0-9]{4}",r["doi"])}
    seen={r["doi"]:r for r in rows(w/"aps.csv") if r["doi"] in ids}
    print("initially missing",len(ids-set(seen)),flush=True)
    for n in [22,1]:
        missing=sorted(ids-set(seen))
        for i in range(0,len(missing),n):
            for r in request(missing[i:i+n]):
                d=r["DOI"].lower()
                if d in ids and d not in seen:
                    issn=sorted(r.get("ISSN",[]))
                    seen[d]=dict(doi=d,journal=registered(issn),issn="|".join(issn),
                                 online=day(r,"published-online"),published=day(r,"published"))
    write(w/"aps_resolved.csv",(seen[d] for d in sorted(seen)))
    print("remaining",len(ids-set(seen)))


if __name__=="__main__":
    main()

"""Build an ISSN map for opaque APS DOIs with the Crossref public prefix cursor."""
import argparse
from pathlib import Path
import time
import json
import re
from urllib.parse import urlencode
from urllib.request import Request,urlopen

from scripts.audit import HEAD,day
from paper_eval.catalog import DATA, write
from paper_eval.registration import registered

URI="https://api.crossref.org/prefixes/10.1103/works?"
FILTER="from-pub-date:2024-01-01,until-pub-date:2026-12-21,type:journal-article"


def collect(work):
    cursor="*"
    found={}
    start=work/"prefix"
    start.mkdir(exist_ok=True,parents=True)
    for part in range(90):
        p=start/f"part{part:03}.json"
        if not p.exists():
            url=URI+urlencode({"filter":FILTER,"select":"DOI,ISSN,published-online,published",
                               "rows":1000,"cursor":cursor})
            for n in range(5):
                try:
                    time.sleep(.5)
                    with urlopen(Request(url,headers=HEAD),timeout=60) as r:
                        msg=json.load(r)["message"]
                        p.write_text(json.dumps(msg))
                    break
                except (OSError,ValueError,KeyError) as e:
                    print("retry",part,n,type(e),str(e)[:60],flush=True)
                    time.sleep(3+4*n)
        msg=json.loads(p.read_text())
        cursor=msg.get("next-cursor")
        for r in msg["items"]:
            doi=r["DOI"].lower()
            if re.fullmatch(r"10\.1103/[a-z0-9]{4}-[a-z0-9]{4}",doi):
                issn=sorted(r.get("ISSN",[]))
                found[doi]=dict(doi=doi,journal=registered(issn),issn="|".join(issn),
                                online=day(r,"published-online"),published=day(r,"published"))
        print(part,len(msg["items"]),msg["total-results"],len(found),flush=True)
        if not cursor or not msg["items"]:
            break
    else:
        raise RuntimeError("unexpected number of pages")
    write(work/"aps.csv",[found[d] for d in sorted(found)])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    collect(p.parse_args().work)

"""Post-lock independent metadata audit. No content is sent out for review.

Uses the DOI and a shortlist of Crossref fields. Searches are serialized.
"""
import argparse
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import re
import time
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
from zipfile import ZipFile
from paper_eval.catalog import DATA, file_hash, rows, write
from scripts.lock import lock

FIELDS="DOI,container-title,ISSN,published-online,published,type,is-referenced-by-count"
API="https://api.crossref.org/works"
HEAD={"User-Agent":"physics-paper-eval/2.0 (https://github.com/0923katouC/physics-paper-eval)"}
TRACE=re.compile(
    r"\b(?:[aA]ccepted (?:for|by|in|[0-9])|published (?:in|by|online|[0-9])|"
    r"submitted to|in press|journal version|doi\s*:|10\.\d{4,9}/|"
    r"physical review|phys\.\s*rev\.|royal astronomical society|"
    r"astronomical journal|astrophysical journal|astronomy (?:and|&) astrophysics|"
    r"science advances|nature (?:physics|astronomy|communications)|"
    r"jcap|jhep|mnras|apjl|apjs|apj|prd|prl|epjc|coupled to the editor)\b",re.I)


def index_dates(src, id_map):
    result={}
    with ZipFile(src) as z, z.open("arxiv-metadata-oai-snapshot.json") as f:
        for line in f:
            head=line[:120]
            m=re.search(rb'"id"\s*:\s*"(\d{4}\.\d{5})"',head)
            if m and m[1].decode() in id_map:
                item=json.loads(line)
                v1=parsedate_to_datetime(item["versions"][0]["created"]).date().isoformat()
                result[id_map[item["id"]]]=v1
    if len(result)!=len(id_map):
        raise ValueError("missing v1 date")
    return result


def request(dois):
    if len(dois)>1:
        url=API+"?"+urlencode({"filter":",".join("doi:"+i for i in dois),
                               "select":FIELDS,"rows":len(dois)})
    else:
        url=API+"/"+quote(dois[0],safe="/")
    for n in range(3):
        time.sleep(.35)
        try:
            with urlopen(Request(url,headers=HEAD),timeout=50) as f:
                d=json.load(f)["message"]
            return d["items"] if len(dois)>1 else [d]
        except (OSError,ValueError,KeyError) as e:
            if getattr(e,"code",0) in (400,404):
                break
            time.sleep(4*(n+1))
    return []


def day(rec,name):
    a=rec.get(name,{}).get("date-parts",[[]])[0]
    return date(*a).isoformat() if len(a)==3 and all(a) else ""


def crossref(key,work):
    cache=work/"crossref.json"
    saved=json.loads(cache.read_text()) if cache.exists() else {}
    def fetch_batch(dois):
        asked=set(dois)
        for record in request(dois):
            doi=record["DOI"].lower()
            if doi not in asked:
                continue
            saved[doi]={k:record[k] for k in FIELDS.split(",") if k in record}
            saved[doi]["fetched_utc"]=datetime.now(timezone.utc).date().isoformat()
        cache.write_text(json.dumps(saved))
    for size in [22,6,1]:
        todo=[r["doi"] for r in key if r["doi"] not in saved]
        for i in range(0,len(todo),size):
            fetch_batch(todo[i:i+size])
            print("Crossref matches",len(saved),"of",len(key),flush=True)
    return saved


def audit(src,work):
    lock(True)
    key=sorted([*rows(DATA/"train.csv"),*rows(DATA/"outcomes.csv")], key=lambda r:r["blind"])
    if file_hash(src)!=json.loads((DATA/"frame.json").read_text())["archive_sha256"]:
        raise ValueError("wrong snapshot")
    dates=index_dates(src,{r["id"]:r["blind"] for r in key})
    saved=crossref(key,work)
    data=[]
    for r in key:
        b=r["blind"]
        rec=saved.get(r["doi"],{})
        pdf=work/"pdf"/(b+".txt")
        trace="unknown"
        if pdf.is_file():
            text=pdf.read_text().split("\f")[0]
            trace="yes" if TRACE.search(text) else "no"
        pub=day(rec,"published")
        online=day(rec,"published-online")
        known=min([s for s in (pub,online) if s],default="")
        data.append(dict(blind=b,v1_submitted=dates[b],published=pub,online=online,
                         v1_earlier=("yes" if known>dates[b] else "no") if known else "unknown",
                         page1_marker=trace,crossref_type=rec.get("type",""),
                         container=" | ".join(rec.get("container-title",[])),
                         issn="|".join(sorted(rec.get("ISSN",[]))),
                         cited_by=rec.get("is-referenced-by-count",""),fetched=rec.get("fetched_utc","")))
    write(DATA/"crossref.csv",data)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("zip",type=Path)
    p.add_argument("work",type=Path)
    a=p.parse_args()
    audit(a.zip,a.work)

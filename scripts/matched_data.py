"""Rebuild vocabulary and the 2025 masked sample, excluding cross-year duplicates."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse
from zipfile import ZipFile
import json
import re
import unicodedata
from email.utils import parsedate_to_datetime

from paper_eval.catalog import (ROOT,DATA,RESULTS,DOI,EXCLUDE,h,field,identify,rows,write,file_hash)
from paper_eval.matched import PHYS,POOLS,OUT,PATH,vectorizer
from scripts.lock import save


def read_zip(archive,work,prior):
    if file_hash(archive)!=json.loads((DATA/"frame.json").read_text())["archive_sha256"]:
        raise ValueError("wrong archive")
    existing={r["id"]:r for r in prior if r["category"] in POOLS and int(r["year"])<=2022}
    skip={r[k] for k in ("doi","title_key") for r in prior}
    seen=Counter()
    news=[]
    training=[]
    with ZipFile(archive) as z, z.open("arxiv-metadata-oai-snapshot.json") as f:
        for line in f:
            m=re.match(rb'^\s*\{\s*"id"\s*:\s*"(\d{4}\.\d{5})"',line[:70])
            if not m:
                continue
            key=m.group(1).decode()
            if key in existing:
                t=existing[key]
                if t["journal"] in POOLS[t["category"]]:
                    training.append(dict(id=key,cat=t["category"],journal=t["journal"],
                                         abstract=json.loads(line)["abstract"]))
            if not key.startswith("25"):
                continue
            r=json.loads(line)
            c=r["categories"].split()[0]
            if field(c) is None:
                continue
            title=" ".join((r["title"] or "").split())
            desc=(r.get("comments") or "").lower()
            doi=(r.get("doi") or "").lower().strip()
            if (EXCLUDE.match(title) or len((r.get("abstract") or "").strip())<100 or
                re.search(r"\b(?:withdrawn|retracted|erratum to|conference proceedings|"
                          r"proceedings of|review article|invited review|lecture notes)\b",desc) or
                not DOI.fullmatch(doi) or len(re.findall(r"10\.\d{4,9}/",doi))>1):
                continue
            vs=r.get("versions") or []
            if not vs or vs[0]["version"]!="v1":
                continue
            tk=h("title",re.sub(r"\W+","",unicodedata.normalize("NFKC",title.casefold())))
            seen[tk]+=1
            seen[doi]+=1
            news.append(dict(id=key,category=c,field=field(c),doi=doi,title_key=tk,
                             v1=parsedate_to_datetime(vs[0]["created"]).date().isoformat()))
    training.sort(key=lambda r:r["id"])
    with (work/"training.jsonl").open("w") as f:
        for r in training:
            f.write(json.dumps(r)+"\n")
    candidate=[r for r in news if r["title_key"] not in skip and r["doi"] not in skip
               and seen[r["title_key"]]==1 and seen[r["doi"]]==1]
    write(work/"candidate.csv",sorted(candidate,key=lambda r:r["id"]))
    print("Training abstracts",len(training),"new eligible",len(candidate),flush=True)


def train(work):
    data=defaultdict(list)
    with (work/"training.jsonl").open() as f:
        for r in map(json.loads,f):
            data[r["cat"]].append(r)
    result={}
    for c in sorted(data):
        r=data[c]
        result[c]=vectorizer([x["abstract"] for x in r],[x["journal"] for x in r])
        print(c,result[c]["n"],len(result[c]["terms"]),flush=True)
    (OUT/"topics.json").write_text(json.dumps(result,sort_keys=True,separators=(",",":"),
                                             allow_nan=False)+"\n")


def select_cards(work,aps,prior):
    # Store only rows needed to resolve a DOI in the source frames.
    new=list(rows(work/"candidate.csv"))
    target={r["doi"] for block in (new,prior) for r in block
            if re.fullmatch(r"10\.1103/[a-z0-9]{4}-[a-z0-9]{4}",r["doi"])}
    if aps:
        write(PATH/"aps_codes.csv",(r for r in rows(aps) if r["doi"] in target))
    table={r["doi"]:r["journal"] for r in rows(PATH/"aps_codes.csv")}
    buckets=defaultdict(list)
    for r in new:
        cat=r["category"]
        journal=table.get(r["doi"],identify(r["doi"]))
        if cat in POOLS and journal in POOLS[cat]:
            buckets[cat,journal].append(dict(r,journal=journal))
    picks=[]
    sizes=[]
    for c in sorted(POOLS):
        n=min(12 if c in PHYS else 8,*(len(buckets[c,j]) for j in POOLS[c]))
        for j in POOLS[c]:
            pool=buckets[c,j]
            sizes.append(dict(category=c,journal=j,available=len(pool),draw=n))
            for r in sorted(pool,key=lambda r:h("matched25",r["id"]))[:n]:
                picks.append(dict(blind=h("match-mask",r["id"])[:10],**{k:v for k,v in r.items() if k!="title_key"}))
    picks.sort(key=lambda r:r["blind"])
    assert len({r["blind"] for r in picks})==len(picks)
    write(work/"key.csv",picks)
    write(work/"cells.csv",sizes)
    write(PATH/"blind_ids.csv", (dict(blind=r["blind"]) for r in picks))
    save(PATH/"draw.json",dict(n=len(picks),key=file_hash(work/"key.csv"),cells=file_hash(work/"cells.csv"),
                               aps=file_hash(PATH/"aps_codes.csv"),short_dois=len(target),mapped=len(table),
                               training=file_hash(work/"training.jsonl"),eligible=file_hash(work/"candidate.csv")))
    print("Second blinded sample",len(picks),"APS DOI resolutions",len(table),"/",len(target))
    counts=Counter()
    for block in (prior,new):
        for r in block:
            journal=table.get(r["doi"],identify(r["doi"]))
            counts[r["id"][:2],r["category"],r["field"],journal]+=1
    write(PATH/"corrected_counts.csv",(dict(year="20"+key[0],category=key[1],field=key[2],journal=key[3],n=n)
                                      for key,n in sorted(counts.items())))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=["prepare","fit","draw"])
    p.add_argument("work",type=Path)
    p.add_argument("--archive",type=Path)
    p.add_argument("--first",type=Path)
    p.add_argument("--aps",type=Path)
    a=p.parse_args()
    for path in [a.work,PATH,OUT]:
        path.mkdir(exist_ok=True,parents=True)
    if a.stage=="prepare":
        read_zip(a.archive,a.work,list(rows(a.first/"eligible.csv")))
    elif a.stage=="fit":
        train(a.work)
    else:
        select_cards(a.work,a.aps,list(rows(a.first/"eligible.csv")))

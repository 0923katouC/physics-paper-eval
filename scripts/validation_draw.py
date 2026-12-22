"""Candidate screening and manifest for the untouched Jan–Jun 2026 cohort."""
import argparse
from collections import Counter,defaultdict
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import re
import unicodedata
from zipfile import ZipFile

from paper_eval.catalog import DATA,DOI,EXCLUDE,field,identify,rows,write,h,file_hash
from paper_eval.matched import POOLS,PHYS
from paper_eval.tempering import VALID, REPORT,learn
from scripts.lock import save


def build(w,aps):
    old=set()
    for src in [w/"real/eligible.csv",w/"matched/candidate.csv"]:
        for r in rows(src):
            old.update((r["doi"],r["title_key"]))
    tally=Counter()
    cand=[]
    with ZipFile(w/"arxiv317.zip") as z, z.open("arxiv-metadata-oai-snapshot.json") as f:
        for line in f:
            if not re.match(rb'^\s*\{\s*"id"\s*:\s*"260[1-6]\.\d{5}"',line[:75]):
                continue
            r=json.loads(line)
            cat=r['categories'].split()[0]
            if field(cat) is None:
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
            tally[doi]+=1
            tally[tk]+=1
            if cat in POOLS:
                cand.append(dict(id=r["id"],category=cat,field=field(cat),doi=doi,title_key=tk,
                                 v1=parsedate_to_datetime(vs[0]["created"]).date().isoformat()))
    cand=[r for r in cand if not ({r['title_key'],r['doi']} & old) and
          tally[r['doi']]==tally[r['title_key']]==1]
    opaque={r["doi"] for r in cand if re.fullmatch(r"10\.1103/[a-z0-9]{4}-[a-z0-9]{4}",r["doi"])}
    if aps:
        from scripts.audit import request,day
        from paper_eval.registration import registered
        table={r["doi"]:r for r in rows(aps) if r["doi"] in opaque}
        missing=sorted(opaque-set(table))
        for i in range(0,len(missing),22):
            for u in request(missing[i:i+22]):
                issn=sorted(u.get("ISSN",[]))
                doi=u["DOI"].lower()
                table[doi]=dict(doi=doi,journal=registered(issn),issn="|".join(issn),
                                online=day(u,"published-online"),published=day(u,"published"))
        write(VALID/"aps_codes.csv",[table[k] for k in sorted(table)])
    mapping={r["doi"]:r["journal"] for r in rows(VALID/"aps_codes.csv")}
    buckets=defaultdict(list)
    for r in cand:
        c=r["category"]
        j=mapping.get(r["doi"],identify(r["doi"]))
        if j in POOLS[c]:
            buckets[c,j].append(dict(r,journal=j))
    keys=[]
    sizes=[]
    for c in sorted(POOLS):
        n=min(8 if c in PHYS else 6,*(len(buckets[c,j]) for j in POOLS[c]))
        for j in POOLS[c]:
            pool=buckets[c,j]
            sizes.append(dict(category=c,journal=j,available=len(pool),draw=n))
            for r in sorted(pool,key=lambda r:h("validate26",r["id"]))[:n]:
                keys.append(dict(blind=h("validate-mask",r["id"])[:10],
                                 **{k:v for k,v in r.items() if k!="title_key"}))
    keys.sort(key=lambda r:r["blind"])
    assert len({r['blind'] for r in keys})==len(keys)
    tmp=w/"validation"
    tmp.mkdir(exist_ok=True)
    write(tmp/"key.csv",keys)
    write(tmp/"cells.csv",sizes)
    write(VALID/"blind_ids.csv",(dict(blind=r['blind']) for r in keys))
    save(VALID/"draw.json",dict(n=len(keys),key=file_hash(tmp/"key.csv"),cells=file_hash(tmp/"cells.csv"),
                                 short_dois=len(opaque),mapped=len(mapping)))
    print("Matched 2026",len(keys),"opaque ISSN links",len(mapping),len(opaque))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("--aps",type=Path)
    a=p.parse_args()
    VALID.mkdir(exist_ok=True)
    REPORT.mkdir(exist_ok=True)
    save(REPORT/"strengths.json",learn())
    build(a.work,a.aps)

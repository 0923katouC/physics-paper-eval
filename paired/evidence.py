"""Build masked, identical English reading packets from the first PDFs.

No venue or target prediction is provided to a reader. The only table released
before review contains random codes, file checksums and packet metadata.
"""
import argparse
from collections import Counter
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import re
import unicodedata
from zipfile import ZipFile

from paper_eval.catalog import DATA, file_hash, rows, write
from paired.draw import checked, TABLE, save
from scripts.cards import sentences, JOURNAL, CUE, METHOD, RESULT, CONTROL, LIMIT, redact, STOP as END_MARK
from scripts.audit import TRACE

BLOCK = re.compile(
    r"(?i)(?:\b(?:journal|issue|pages? proofs?|editor|pre-?print|copyright|affiliations?|"
    r"arxiv|DOI|submitted|accepted|published|publishing|university|universita|institute|institut|"
    r"department|laboratory|collaboration authors|correspondence|e-?mail|acknowledg\w*|PACS|ORCID|"
    r"american physical society|IOP|elsevier|springer|AAS|AAStex\w*|Nature (?:Physics|Astronomy|Communications)|"
    r"prl|prd|pra|prb|prc|pre|prx|prr|jhep|jcap|cqg|epjc|mnras|apj|apjl|apjs|pasj|scipost)\b|"
    r"\b10\.\d{4,9}/|\b(?:https?://|www\.)|@|<\||\|>|[\u0000-\u0008]|"
    r"\b(?:0[7-9]|[1-3]\d)(?:0[1-9]|1[0-2])\.\d{4,5}\b|\b(?:A&A|A\\. Astrophys\\.)\b|"
    r"\b(?:this|our|the present) (?:short|brief) (?:note|report)|\b(?:fig\.?|table) \d+:\s*$)")
LOCATOR = re.compile(r"(?i)\b(?:letter|rapid communication|brief report|short communication|article|manuscript)\b")
NOISE = re.compile(r"\b(?:\d{3}[- ]\d{4}|20\d\d[A-Z][a-z]{2}\d+)\b|[†‡©]|"
                   r"^\s*(?:[\d,()\s]+$|(?:arXiv|Contents|Correspondence|Key words|Vol\.))")
BIB = re.compile(r"(?im)^\s*(?:(?:[0-9IVX]+[. ]+)?references|bibliography|"
                 r"acknowledg(?:e)?ments?|licen[sc]e|author contributions|data availability(?: statement)?)\s*\.?\s*$")
SECTION = re.compile(r"(?i)^(?:[IVX\d]+[.\s]+)?(?:abstract|introduction|background|summary)\b")
STOP = re.compile(r"(?im)^\s*(?:\[[0-9]{1,3}\]\s+[A-Z]\.|[A-Z][a-z]{2,}, [A-Z]\.).{0,90}$")
NAMES = re.compile(r"(?i)\b(?:research council|observatory of|univ\.|fellowship|national laboratory|"
                  r"research foundation|sponsored|grants?|funded by|financially|funding|supported by (?:the|a grant)|"
                  r"personal communication|campus cluster|postal code|c/o |street|road|universities|science foundation|"
                  r"office of (?:nuclear|science)|science user facility|mission directorate|data centre|user facility|"
                  r"provided by (?:the )?(?:NASA|ESA)|acknowledge|contract no|computing resources|sciences council|"
                  r"we thank|financial support|all rights|electronic address|corresponding author|"
                  r"available at|data availability)\b")


def index(work,archive):
    rec=checked(work)
    ids={r["id"]:r["blind"] for r in rec}
    assert file_hash(archive)==json.loads((DATA/"frame.json").read_text())["archive_sha256"]
    meta={}
    with ZipFile(archive) as z,z.open("arxiv-metadata-oai-snapshot.json") as f:
        for raw in f:
            m=re.search(rb'"id"\s*:\s*"((?:20|23)\d\d\.\d{5})"',raw[:80])
            if not m or m[1].decode() not in ids:
                continue
            r=json.loads(raw)
            date=parsedate_to_datetime(r["versions"][0]["created"]).date().isoformat()
            meta[ids[r["id"]]]=dict(title=" ".join(r["title"].split()),
                                    names=[p[0] for p in r["authors_parsed"] if p and len(p[0])>=3],
                                    date=date)
    assert set(meta)==set(ids.values())
    save(work/"mask_only.json",meta)
    print("Indexed",len(meta),"first-submission dates and identity filters")


def clean(s):
    s=unicodedata.normalize("NFKC",s)
    s=re.sub(r"(?<=[a-z])-\s*\n\s*(?=[a-z])","",s)
    s=LOCATOR.sub("work",s)
    s=re.sub(r"(?i)laboratories \([^)]{1,65}\)", "laboratories",s)
    s=re.sub(r"(?i)by the (?:[A-Z][a-z]+ )?collaboration", "by the collaboration",s)
    s=re.sub(r"\b[A-Z][a-z]{2,}(?:[- ][A-Z][a-z]{2,}){0,2} (?:and|&) [A-Z][a-z]{2,} \(\d{4}[a-z]?\)",
             "[ref]",s)
    s=re.sub(r"(?i)\b(?:astronomy & astrophysics|physical review(?: letters)?|physics letters)\b","",s)
    s=redact(s)
    s=re.sub(r"\s+"," ",s).strip()
    return s


def identity(meta):
    # Remove an exact title when a page header is present. Names followed by
    # a comma, initials or an author-year are literary markers, not field names.
    title=" ".join(unicodedata.normalize("NFKC",meta["title"]).split())
    names=sorted({n for n in meta["names"] if re.fullmatch(r"[A-Za-z]{3,24}",n)})[:2000]
    rx=None
    if names:
        rx=re.compile(r"\b(?:"+"|".join(names)+r")\s*(?:,\s*[A-Z]\.|\(\s*(?:19|20)\d\d|et al\b)")
    return title,rx


def usable(s,title,names):
    if not s or re.search(r"\b(?:Nature|Science)\b", s) or BLOCK.search(s) or NOISE.search(s) or NAMES.search(s) or JOURNAL.search(s):
        return False
    if len(title)>=14 and title.casefold() in s.casefold():
        return False
    if re.search(r"\b[A-Z]\.\s*(?:[A-Z]\.\s*)?[A-Z][a-z]{2,}\s*,\s*[A-Z]\.",s):
        return False
    if names and names.search(s):
        return False
    return True


def clean_contents(raw):
    # Lengthy articles often list References and Acknowledgments on the contents
    # page. Such a heading near the front should not discard all later results.
    pages=raw.split("\f")
    for i in range(min(6,max(0,(len(pages)-1)//4))):
        if not pages[i].strip():
            continue
        labels=re.findall(r"(?m)^\s*\[(\d{1,3})\]",pages[i])
        if len(labels)>8 and len(set(labels))<len(labels) and "1" not in labels:
            # Repeated literature indexes in early data tables do not start a bibliography.
            pages[i]=re.sub(r"(?m)^([ \t]*)\[\d{1,3}\]",r"\1[ref]",pages[i])
        if END_MARK.search(pages[i]) and len(STOP.findall(pages[i]))<2:
            pages[i]=END_MARK.sub("\n",pages[i])
    return "\f".join(pages)


def pool(raw,meta):
    title,names=identity(meta)
    raw=LOCATOR.sub("work",clean_contents(raw))
    extracted,sections=sentences(raw)
    cand=[]
    seen=set()
    for page,opening,t in extracted:
        s=clean(t)
        if not usable(s,title,names):
            continue
        if len(re.findall(r"[a-zA-Z]{3,}",s))<8 or s.count("[ref]")>3:
            continue
        if len(re.findall(r"\b[A-Z][a-z]+\b",s))>=10 and not CUE.search(s):
            continue
        if not re.search(r"\b(?:and|the|of|in|from|to|are|was|a|that|is|we)\b",s,re.I):
            continue
        if s[:48] not in seen:
            cand.append((page,opening,s))
            seen.add(s[:48])
    return cand,sections


def short(cand,sections):
    if not cand:
        return []
    last=max(t[0] for t in cand)
    start=[k for k,t in enumerate(cand) if t[1]][:12] or list(range(min(12,len(cand))))
    body=[k for k,t in enumerate(cand) if not t[1] and t[0]>1]
    if not body:
        return []
    chosen=set()

    def take(part,score,n):
        options=[]
        for i in part:
            if i in chosen:
                continue
            p,_,s=cand[i]
            tail=p/last+int(any(0<=p-a<=2 for a in sections))
            f=[float(bool(r.search(s))) for r in (CUE,METHOD,RESULT,CONTROL,LIMIT)]
            f.extend([tail,float(bool(re.search(r"\b[0-9]+(?:\.[0-9]+)?\b",s))),i/max(len(cand),1)])
            quality=score(*f)-abs(175-len(s))/420-s.count("[ref]")*.22
            options.append((-quality,i))
        for _,i in sorted(options)[:n]:
            chosen.add(i)

    take(start,lambda c,m,r,d,l,t,v,z: 2*c+m+r-2*z,3)
    take(body,lambda c,m,r,d,l,t,v,z: 3*c+2*r+t+v,3)
    take(body,lambda c,m,r,d,l,t,v,z: 3*d+1.5*r+c+v+.35*t,2)
    take(body,lambda c,m,r,d,l,t,v,z: 3*l+c+r+.45*t,2)
    take(body,lambda c,m,r,d,l,t,v,z: 3*m+c+r-z,1)
    take(body,lambda c,m,r,d,l,t,v,z: 2*c+r+d+l+t,1)
    return [(cand[k][0],cand[k][2]) for k in sorted(chosen)]


def extended(raw,meta,cand,selected):
    # Expand usable paragraphs and retain reachable mathematical expressions.
    # Include appendices after the bibliography where a clear heading is found.
    title,names=identity(meta)
    pages=unicodedata.normalize("NFKC",clean_contents(raw)).split("\f")
    start=max(1,min((p for p,a,s in cand if a and CUE.search(s)),default=1))
    lines=[]
    appendix=re.compile(r"(?im)^(?:appendix|supplementary (?:text|materials?|information))\b")
    ready=False
    in_refs=False
    for p,page in enumerate(pages,1):
        if p<start: continue
        for block in re.split(r"\n\s*\n",page):
            if not block.strip(): continue
            rawlines=[s.strip() for s in block.splitlines() if s.strip()]
            if not rawlines: continue
            if BIB.match(block.strip()) or len(STOP.findall(block))>=2:
                in_refs=True
            if appendix.match(block.strip()):
                in_refs=False
                ready=True
            if in_refs:continue
            if not ready:
                for i,v in enumerate(rawlines):
                    if SECTION.search(v) or re.search(r"\b(?:We (?:present|investigate|report|show|consider|derive|analy[sz]e)|"
                                                       r"Here we |This (?:work|study|paper) |In this (?:work|paper|letter))",v):
                        ready=True
                        rawlines=rawlines[i:]
                        break
                if not ready and p>start: ready=True
            if not ready: continue
            rawlines=[s for s in rawlines if not BLOCK.search(s) and not NAMES.search(s)
                      and not re.fullmatch(r"(?:\d{1,3}|[−–-] [0-9]{1,3} [−–-])",s)]
            t=clean("\n".join(rawlines))
            if not usable(t,title,names) or len(t)<30:continue
            if len(re.findall(r"[a-z]{3,}",t))<4:continue
            cap=re.findall(r"\b[A-Z][a-z]{2,}\b",t)
            if len(cap)>11 and len(cap)*12>len(t):continue
            if len(re.findall(r"\[\d+\]",t))>4:continue
            parts=re.split(r"(?<=[.!?]) (?=[A-Z])",t)
            point=""
            for a in parts:
                if len(point)+len(a)>620 and point:
                    lines.append((p,point))
                    point=""
                point=(point+" "+a).strip()
            if point:lines.append((p,point))
    out=[]
    base={t for _,t in selected}
    for p,s in lines:
        if not any(t in s for t in base):
            out.append((p,s[:1350]))
    # Include the primary excerpts unchanged. On very long texts, sample over
    # the full page sequence, never only a prefix. Report coverage separately.
    subset=[]
    for div in range(1, max(len(out),1)+2):
        subset=out[::div]
        if sum(len(t) for _,t in subset)<=36000 and len(subset)<210:break
    return sorted(list(selected)+subset,key=lambda t:t[0]),len(out),sum(len(t) for _,t in out)


def build(work,pack):
    meta=json.loads((work/"mask_only.json").read_text())
    pack.mkdir(exist_ok=True,parents=True)
    rec=checked(work)
    manifest=[]
    screen=[]
    for item in rec:
        b=item["blind"]
        pdf=work/"pdf"/(b+".pdf")
        txt=pdf.with_suffix(".txt")
        if not (pdf.is_file() and txt.is_file()):
            raw=""
            sha=""
        else:
            raw=txt.read_text(encoding="utf8")
            sha=file_hash(pdf)
        info=meta[b]
        cand,sections=pool(raw,info)
        parts=short(cand,sections)
        for long in range(1+int(item["long_form"])):
            name=b+("-long" if long else "")
            used=parts
            available=chars=0
            if long and parts:
                used,available,chars=extended(raw,info,cand,parts)
            enough=len(parts)>=4 and len({p for p,t in parts if p>1})>=1
            card=dict(year=info["date"][:4],items=[s for p,s in used],eligible=enough)
            dest=pack/(name+".json")
            save(dest,card)
            manifest.append(dict(code=name,blind=b,long_form=long,sha256_pdf=sha,
                                 sha256_packet=file_hash(dest),fragments=len(used),
                                 eligible=int(enough),pages=",".join(str(p) for p,t in used),
                                 chars=sum(len(t) for p,t in used),extra_available=available,
                                 extra_chars_available=chars))
        screen.append(dict(blind=b,first_date=info["date"],page1=int(bool(TRACE.search(raw.split("\f")[0])))))
    save(pack/"index.json",{r["code"]:r["sha256_packet"] for r in manifest})
    write(work/"date_check.csv",screen)
    write(TABLE/"packets.csv",manifest)
    print("Packets",len(manifest),"eligible",Counter((r["long_form"],r["eligible"]) for r in manifest))
    print("SHA-256",file_hash(TABLE/"packets.csv"))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("work",type=Path)
    p.add_argument("--archive",type=Path)
    p.add_argument("--pack",type=Path)
    args=p.parse_args()
    if args.archive: index(args.work,args.archive)
    if args.pack: build(args.work,args.pack)

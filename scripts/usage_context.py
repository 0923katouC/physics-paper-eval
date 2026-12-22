"""Locate possible in-text citations for manual reading. Never generates use labels."""
import argparse
import json
from pathlib import Path
import re
import unicodedata

from paper_eval.catalog import DATA, RESULTS, rows
from scripts.usage_pairs import path

CITE = re.compile(r"\[(?:(?:[Ss]ee\s+)?(?:e\.g\.[,]?\s+)?(?:[Rr]efs?\.\s+)?)?(?:\s*\d{1,3}\s*[,;–−—\-]?\s*)+\]")
ENTRY = re.compile(r"(?:^|[\n\f])\s*\[([0-9]{1,3})\]\s*[A-Za-zÀ-ž(\\]")
YEAR = re.compile(r"\b(?:19|20)\d\d[a-z]?\b")


def plain(text):
    a = text.replace("ﬁ", "fi").replace("ﬂ", "fl").replace("ﬀ", "ff")
    return "".join(s for s in unicodedata.normalize("NFKD",a) if not unicodedata.combining(s))


def contains(token, target):
    for piece in re.split(r"[,;]",token[1:-1]):
        parts = re.findall(r"\d+",piece)
        if parts and int(parts[0])<=target<=int(parts[-1]):
            return True
    return False


def contexts(root,indices,room=190,max_hits=3,show_ref=False,query=None):
    # Only identifiers necessary to find the text are used. No scores enter the display.
    meta = json.loads((root/"usage_meta.json").read_text())
    book = {r["id"]: {k:r[k] for k in ("blind","doi","cohort")} for r in rows(RESULTS/"all_papers.csv")}
    pairs = list(rows(DATA/"usage_pairs.csv"))
    for number in indices:
        r = pairs[number-1]
        old = r["earlier"]
        title = meta[old]["title"]
        text = plain(path(root,book[r["later"]]).read_text(encoding="utf8"))
        text = re.sub(r"\S+@\S+", "[contact]", text)
        tokens = [old,book[old]["doi"].lower()]
        ix = min(text.lower().index(t) for t in tokens if t in text.lower())
        cut = text[:ix]
        entries = list(ENTRY.finditer(cut))
        ref = entries[-1] if entries and ix - entries[-1].start()<1800 else None
        if ref:
            k = int(ref[1])
            label = "ref " + str(k)
            candidates = [m for m in CITE.finditer(text) if contains(m[0],k)
                          and not ref.start() <= m.start() < ref.end()]
        else:
            name = plain(meta[old]["authors"][0][0])
            label = name
            candidates = list(re.finditer(r"\b"+re.escape(name)+r"\b",cut[:-75],re.I))
            near = [m for m in candidates if YEAR.search(cut[m.end():m.end()+85])]
            candidates = near or candidates
        if not ref and not query:
            # Include author-year citations in appendices following the bibliography.
            for m in re.compile(r"\b"+re.escape(name)+r"\b",re.I).finditer(text,ix+len(old)):
                if YEAR.search(text[m.end():m.end()+85]):
                    candidates.append(m)
        if query:
            candidates = list(re.finditer(query,text,re.I))
        print(f"{number} ({label}, {len(candidates)}) {title[:125]}")
        if show_ref or not candidates:
            print("  bib",int(r["ref_page"])," ".join(text[ix-180:ix+12].split()))
        used = -1
        n = 0
        for m in candidates:
            if m.start() < used:
                continue
            p = text.count("\f",0,m.start())+1
            before = " ".join(text[max(0,m.start()-room):m.start()].split())
            after = " ".join(text[m.end():m.end()+room].split())
            print(f"  p{p} {before} <<{m[0]}>> {after}")
            n += 1
            used = m.end()+room//2
            if n>=max_hits:
                break


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("indices",nargs="+",type=int)
    p.add_argument("--range",action="store_true")
    p.add_argument("--room",type=int,default=190)
    p.add_argument("--hits",type=int,default=3)
    p.add_argument("--ref",action="store_true")
    p.add_argument("--query")
    a=p.parse_args()
    idx=range(a.indices[0],a.indices[-1]+1) if a.range else a.indices
    contexts(a.root,idx,a.room,a.hits,a.ref,a.query)

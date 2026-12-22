"""Evidence triage; never use keywords to produce scores.

Only local reading aids. No labels, journal references, categories or identifiers
are taken from metadata, except for random blind codes and their row order.
"""
from pathlib import Path
import argparse
import json
import re
import unicodedata
from paper_eval.catalog import DATA, rows

STOP = re.compile(r"^\s*(?:\d+[.)]?\s+|[ivx]+\.\s+)?(?:references|bibliography|acknowledg(?:e)?ments?|"
                  r"data availability(?: statement)?|author contributions|end matter)\s*[:.]?\s*$", re.I | re.M)
HEAD = re.compile(r"(?im)^\s*(?:[IVX0-9]+[.)]?\s*)?(?:introduction|abstract|conclusions?.{0,25}|"
                  r"summary.{0,20}|results(?: and discussion)?|discussion)\s*[:.]?\s*$")
JOURNAL = re.compile(r"\b(?:phys(?:ical)?\.?\s*rev(?:iew)?\.?|Nature\s+(?:Astronomy|Physics|Communications)|"
    r"Science Advances|Journal of (?:High Energy|Cosmology|Physics)|AAS Journals?|Elsevier|Springer|"
    r"IOP Publishing|Royal Astronomical Society|Astronomy (?:and|&) Astrophysics|(?:Astro)?physical Journal|"
    r"Astronomical (?:Journal|Society)|American Physical Society|APS physics|SciPost|arxiv|preprint (?:submitted|version)|"
    r"mnras|apjl?s?|jhep|jcap|PRL|PRD|PRX|PRB|PRA|EPJC|doi\b|[a-z-]+\.org/|[a-z]+\.edu|"
    r"submitted to|accepted for|manuscript|corresponding author|copyright|all rights reserved|"
    r"received\s+\d|accepted\s+\d|university|department|institute|@)\b", re.I)
CUE = re.compile(r"\b(?:we (?:have |also |further |can |thus |here )?(?:find|found|show|prove|demonstrat\w*|confirm|report|"
                 r"constrain|obtain|establish|measure|observe|present|derive|detect|calculate|conclude|determine|achieve|"
                 r"introduce|develop|discover|identify|construct)|(?:results?|observations?|analysis|calculations?|data) "
                 r"(?:show|indicate|suggest|imply|confirm|reveal|demonstrate)\w*|first time|our main|"
                 r"(?:our|this) (?:work|study|paper)|our results|upper limit|we have shown|we rule out)\b",re.I)
CONTROL = re.compile(r"\b(?:in contrast|previous\w*|earlier|improv\w*|compared|consistent|inconsistent|in agreement|"
                     r"relative to|rule[ds]? out|more than|less than|unlike|benchmark\w*|"
                     r"independent\w*|cross[- ]check\w*|difference|convergence|theorem|validat\w*)\b",re.I)
LIMIT = re.compile(r"\b(?:however|uncertain\w*|assum\w*|degenerac\w*|limitation\w*|caveat\w*|sensitive to|"
                   r"systematic\w*|only valid|bias\w*|caution|robust\w*|approximat\w*|not yet|"
                   r"cannot|could not|remains? (?:to|unclear)|restrict\w*|neglect\w*|error\w*)\b",re.I)
METHOD = re.compile(r"\b(?:using|based on|method|simulat\w*|dataset\w*|experiment\w*|measur\w*|sample|"
                    r"model|proof|bounds?|derive\w*|ansatz|observ\w*|algorithm|formalism|fit\w*|"
                    r"correlation|approximation|perturb\w*|analysis|framework|equations?)\b",re.I)
RESULT = re.compile(r"\b(?:significant\w*|excluded|precision|observed|limit|detected|solution|"
                    r"constraint\w*|predic\w*|obtain\w*|yield\w*|evidence|lead[s]? to|increase\w*|"
                    r"decrease\w*|impli\w*|reduce\w*|accurac\w*|agreement|confirm\w*)\b|[%±σ]",re.I)


def redact(s):
    s = re.sub(r"\b(?:[A-Z][a-z]+(?:[- ][A-Z][a-z]+)?|[A-Z]+)\s+et al[.]?", "[ref]", s)
    s = re.sub(r"\((?:[A-Z][a-z]+[^()]{0,30}?)?(?:19|20)\d\d[^()]{0,20}\)", "[ref]", s)
    s = re.sub(r"\[[\d,;\s–-]+\]", "[ref]", s)
    s = re.sub(r"\b(?:19|20)\d{2}\.\d{4,5}(?:v\d+)?\b", "[ref]", s)
    return re.sub(r"\s+", " ", s).strip()


def sentences(raw):
    out = []
    sections, preface = [], True
    for i, page in enumerate(unicodedata.normalize("NFKC", raw).split("\f"), 1):
        if not page.strip():
            continue
        stop = STOP.search(page)
        if stop and i >= 2:
            page = page[:stop.start()]
        if i > 1 and len(re.findall(r"(?m)^\s*\[\d{1,3}\]",page)) > 8:
            page = page.split("\n[1]")[0] if "\n[1]" in page else page
            if len(re.findall(r"(?m)^\s*\[\d{1,3}\]",page)) > 8:
                break
        pieces = re.split(r"(\n\s*\n|\n(?=[A-Z]{4,}\s*$))", HEAD.sub(lambda m:"\n\n"+m[0].strip()+"\n\n", page))
        for para in pieces:
            if not para.strip():
                continue
            if HEAD.fullmatch(para):
                if re.search(r"intro",para,re.I):
                    preface = False
                if re.search("summary|conclusion|discussion|result",para,re.I):
                    sections.append(i)
                continue
            if i > 1:
                preface = False
            t = "\n".join(line for line in para.splitlines() if not JOURNAL.search(line))
            t = re.sub(r"(?<=[a-z])-\s*\n\s*(?=[a-z])", "", t)
            t = re.sub(r"\s+", " ", t).strip()
            t = re.sub(r"^(?:Abstract|ABSTRACT|Aims|Results|Methods|Conclusions)[. :—–-]+", "", t)
            for s in re.split(r"(?<=[.?!])\s+(?=[A-Z(])",t):
                s = redact(s)
                if i == 1:
                    s = re.sub(r"^(?:[A-Z][a-zA-Z-]+ ){1,4}(?:\[ref\] )?(?=We |A |In this |Here[, ])","",s)
                if not 56 <= len(s) <= 560 or JOURNAL.search(s) or "@" in s:
                    continue
                if i==1 and (not re.search(r"\b(?:we|are|were|is|can|has|have|will|shows?|demonstrates?|presents?|describes?|observed|our|may|found|was|reveals?|provides?|report|derive|could)\b",s,re.I)
                             or re.search(r"(?:\b[A-Z][a-z]+[1-9]?\s+[A-Z][a-z]+[1-9]?[, ]*$|\b[A-Z]\.$|[a-z]+[1-9],|\d{3}-\d{4})",s)):
                    continue
                if (re.search(r"†|‡|[a-z]{2,}\d+[, ]+\d|\b(?:CNRS|Université|Universidad|Departamento|Instituto|laboratory|CERN-TH|tel:|faculty|universität|institut|università|academy|collaboration authors)\b",s,re.I)
                    or (i<3 and len(re.findall(r"\b[A-Z][a-z]{2,}",s))>=6 and not CUE.search(s))):
                    continue
                if s.startswith("[") or len(re.findall(r"\b[a-z]{3,}\b",s)) < 7:
                    continue
                if re.search(r"\b(?:grants?|acknowledg\w*|funded|fellowship|financial support|grateful|"
                             r"we thank|thank[s]? to|affiliation|available at|this research was supported)\b",s,re.I):
                    continue
                if len(re.findall(r"\d{4}[.,;)]",s))>3 or s.count("[ref]")>3:
                    continue
                out.append((i, preface, s))
        if stop and i >= 2:
            break
    return out, sections


def select(raw, extended=False):
    candidates, sections = sentences(raw)
    if not candidates:
        return []
    last = candidates[-1][0]
    chosen = []
    def add(pool, fn, count=1):
        used = {r[1] for r in chosen}
        for page, pre, s in sorted(pool, key=lambda r: -fn(r)):
            if s in used or any(s[:40] in t for t in used):
                continue
            chosen.append((page,s))
            used.add(s)
            count -= 1
            if count == 0:
                return
    def context(r):
        i, pre, s = r
        return (2*bool(CUE.search(s)) + bool(METHOD.search(s)) + bool(RESULT.search(s)) -
                len(s)/350 - s.count("[ref]")/3)
    def late(r):
        i, pre, s = r
        return 1.7*i/last + 1.5*any(0<=i-z<2 for z in sections) - len(s)/360 - s.count("[ref]")/2
    def result(r):
        s = r[-1]
        return late(r)+4*bool(CUE.search(s))+2*bool(RESULT.search(s))+bool(re.search(r"\d",s))
    opening = [r for r in candidates if r[1]][:14] or candidates[:14]
    body = [r for r in candidates if r[0]>1 and not r[1]] or [r for r in candidates if not r[1]]
    add(opening[:7], lambda r:context(r)-opening.index(r)/2)
    add(opening, lambda r:context(r)+2*bool(RESULT.search(r[-1])))
    add(body,result, 3 if extended else 1)
    add(body,lambda r:late(r)+3*bool(CONTROL.search(r[-1]))+bool(RESULT.search(r[-1]))+bool(CUE.search(r[-1])),2 if extended else 1)
    add(body,lambda r:late(r)+4*bool(LIMIT.search(r[-1]))+bool(RESULT.search(r[-1])),2 if extended else 1)
    if extended:
        add(body,lambda r:context(r)+3*bool(METHOD.search(r[-1]))+bool(LIMIT.search(r[-1])),3)
        add(opening,context,2)
    return chosen


def show(work, indices, extended=False):
    keys = list(rows(DATA / "blind_ids.csv"))
    for n in indices:
        key = keys[n-1]["blind"]
        txt = work / "pdf" / (key+".txt")
        if not txt.exists():
            print(n,"unavailable")
            continue
        card = select(txt.read_text(), extended)
        print(n, " ".join(f"[{p}]{s}" for p,s in card))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("indices", nargs="+", type=int)
    p.add_argument("--range", action="store_true")
    p.add_argument("--more", action="store_true")
    a = p.parse_args()
    show(a.work, range(a.indices[0],a.indices[-1]+1) if a.range else a.indices, a.more)

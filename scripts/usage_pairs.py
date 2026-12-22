"""Locate explicit references to earlier members of this corpus, before grading use."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path
import re
import unicodedata
from zipfile import ZipFile

from paper_eval.catalog import DATA, RESULTS, rows, write, h, file_hash

FOLDER = dict(train="real", test="real", open="real", matched="matched", validation="validation")
ARXIV = re.compile(r"(?<![\w.])(2[1-6]\d\d\.\d{5})(?:v\d+)?(?!\w)", re.I)


def path(root, record):
    return root / FOLDER[record["cohort"]] / "pdf" / (record["blind"] + ".txt")


def normalize_name(name):
    t = unicodedata.normalize("NFKD", name).casefold()
    return "".join(s for s in t if s.isalpha())


def author_keys(authors):
    keys = set()
    unknown = not authors
    for a in authors:
        surname = normalize_name(a[0])
        first = normalize_name(a[1]) if len(a) > 1 else ""
        if not first or not surname or "collaboration" in surname or "team" in surname:
            unknown = True
        else:
            keys.add((surname, first[0]))
    return keys, unknown


def lookup(archive, wanted):
    if file_hash(archive) != json.loads((DATA/"frame.json").read_text())["archive_sha256"]:
        raise ValueError("Unexpected arXiv archive")
    data = {}
    with ZipFile(archive) as z, z.open("arxiv-metadata-oai-snapshot.json") as f:
        for line in f:
            m = re.match(rb'^\s*\{\s*"id"\s*:\s*"(\d{4}\.\d{5})"', line[:70])
            if m and m.group(1).decode() in wanted:
                r = json.loads(line)
                data[r["id"]] = dict(authors=r["authors_parsed"], title=" ".join(r["title"].split()))
    assert set(data) == wanted
    return data


def candidates(root):
    corpus = {r["id"]:r for r in rows(RESULTS/"all_papers.csv") if r["S"] and r["kind"]=="journal-article"}
    dois = {r["doi"].lower():r["id"] for r in corpus.values()}
    pattern = re.compile(r"(?<![0-9])(?:"+"|".join(map(re.escape, sorted(dois,key=len,reverse=True)))+
                         r")(?![\w/-]|\.\w)", re.I)
    marks = defaultdict(set)
    for later, r in corpus.items():
        text = path(root, r).read_text(encoding="utf8")
        for label, rx in (("arxiv", ARXIV), ("doi", pattern)):
            for m in rx.finditer(text):
                earlier = m[1] if label == "arxiv" else dois[m[0].lower()]
                if earlier not in corpus:
                    continue
                delay = (date.fromisoformat(r["v1_date"]) - date.fromisoformat(corpus[earlier]["v1_date"])).days
                if delay >= 90:
                    marks[earlier,later,delay].add((text.count("\f",0,m.start())+1, label))
    pairs = []
    for (earlier,later,delay), found in marks.items():
        b = h("use-eval-v1",earlier+"/"+later)
        pairs.append(dict(pair=b[:12], earlier=earlier, later=later, days=delay,
                          identifier="+".join(sorted({t for n,t in found})),
                          ref_page=min(n for n,t in found)))
    pairs.sort(key=lambda r:r["pair"])
    assert len({r["pair"] for r in pairs}) == len(pairs)
    return pairs


def build(root):
    pairs = candidates(root)
    print("Explicit identifiers",len(pairs),len({r["earlier"] for r in pairs}),flush=True)
    wanted = {r[k] for r in pairs for k in ("earlier","later")}
    authors = lookup(root/"arxiv317.zip",wanted)
    (root/"usage_meta.json").write_text(json.dumps(authors, ensure_ascii=False),encoding="utf8")
    seen = set()
    for r in pairs:
        r["primary"] = int(r["earlier"] not in seen)
        seen.add(r["earlier"])
        a, b = [author_keys(authors[r[k]]["authors"]) for k in ("earlier","later")]
        r["author_match"] = "possible" if a[0]&b[0] else "incomplete" if a[1] or b[1] else "none"
    write(DATA/"usage_pairs.csv",pairs)
    print("Author check",Counter(r["author_match"] for r in pairs))
    print(file_hash(DATA/"usage_pairs.csv"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    build(parser.parse_args().root)

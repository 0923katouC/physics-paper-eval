"""Construct a time-split frame from the pinned CC0 arXiv metadata ZIP.

Usage from the repository root: python -m scripts.build_frame ZIP WORK
All article text, including metadata titles, stays outside the repository.
"""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import unicodedata
from zipfile import ZipFile

from paper_eval.catalog import (DATA, DOI, EXCLUDE, SEED, field, file_hash, h,
                                identify, quota, rows, write)


def scan(src, work):
    counts = Counter()
    doicounts, titlecounts = Counter(), Counter()
    path = work / "screen.csv"
    with ZipFile(src) as z, z.open("arxiv-metadata-oai-snapshot.json") as raw, path.open("w", encoding="utf8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow("id year category field doi journal title_key versions".split())
        for line in raw:
            counts["snapshot"] += 1
            r = json.loads(line)
            key = r["id"]
            if not re.fullmatch(r"(?:19|2[0-4])\d\d\.\d{5}", key):
                continue
            counts["2019_24"] += 1
            cat = r["categories"].split()[0]
            group = field(cat)
            if not group:
                continue
            counts["physics"] += 1
            title = " ".join((r["title"] or "").split())
            desc = (r.get("comments") or "").lower()
            abstract = r.get("abstract") or ""
            if (EXCLUDE.match(title) or len(abstract.strip()) < 100 or
                re.search(r"\b(?:withdrawn|retracted|erratum to|conference proceedings|"
                          r"proceedings of|review article|invited review|lecture notes)\b", desc)):
                counts["screen_out"] += 1
                continue
            vs = r.get("versions") or []
            if not vs or vs[0]["version"] != "v1":
                counts["missing_version"] += 1
                continue
            doi = (r.get("doi") or "").strip().lower()
            if not DOI.fullmatch(doi) or doi.count("10.") > 1 and len(re.findall(r"10\.\d{4,9}/", doi)) > 1:
                counts["doi_missing_or_ambiguous"] += 1
                continue
            title_key = h("title", re.sub(r"\W+", "", unicodedata.normalize("NFKC", title.casefold())))
            titlecounts[title_key] += 1
            doicounts[doi] += 1
            writer.writerow([key, "20"+key[:2], cat, group, doi, identify(doi), title_key, len(vs)])
    valid = []
    for r in rows(path):
        if doicounts[r["doi"]] != 1 or titlecounts[r["title_key"]] != 1:
            counts["duplicate"] += 1
            continue
        counts["single_doi"] += 1
        if r["journal"] != "OTHER":
            counts["in_catalog"] += 1
        valid.append(r)
    valid.sort(key=lambda r: r["id"])
    write(work / "eligible.csv", valid)
    agg = Counter((r["year"], r["category"], r["field"], r["journal"]) for r in valid)
    write(DATA / "frame_counts.csv",
          (dict(year=y, category=c, field=g, journal=j, n=agg[y,c,g,j]) for y,c,g,j in sorted(agg)))
    summary = {"dataset": "Cornell-University/arxiv", "version": 317, "archive_sha256": file_hash(src),
               "eligible_sha256": file_hash(work / "eligible.csv"), "screen": dict(counts), "seed": SEED}
    (DATA / "frame.json").write_text(json.dumps(summary, indent=2) + "\n")
    return valid


def draw(valid, work):
    # The random challenge is drawn first. No pair can straddle the two test designs.
    locked = set()
    picks, sizes = [], []

    def take(pool, tag, n, group, stratum):
        ordered = sorted(pool, key=lambda r: h(tag, r["id"]))
        sizes.append(dict(split=group, stratum=stratum, available=len(pool), target=n, selected=min(n, len(pool))))
        for r in ordered[:n]:
            assert r["id"] not in locked
            locked.add(r["id"])
            picks.append(dict(blind=h("mask", r["id"])[:10], split=group, stratum=stratum,
                              **{k: r[k] for k in "id year category field doi journal versions".split()}))

    take([r for r in valid if r["year"] == "2024"], "open", 120, "open", "all")
    for group, years in [("train", {"2021", "2022"}), ("test", {"2024"})]:
        pools = defaultdict(list)
        for r in valid:
            if r["year"] in years and r["id"] not in locked:
                for f in ("*", r["field"]):
                    pools[r["journal"], f].append(r)
        for j, f, n in quota():
            stratum = f"{j}/{f}"
            take(pools[j, f], f"{group}/{stratum}", n, group, stratum)
    picks.sort(key=lambda r: r["blind"])
    assert len({r["blind"] for r in picks}) == len(picks)
    write(work / "key.csv", picks)
    write(work / "cells.csv", sizes)
    write(DATA / "blind_ids.csv", (dict(blind=r["blind"]) for r in picks))
    a = {name: file_hash(work / name) for name in ["key.csv", "cells.csv"]}
    (DATA / "draw_hashes.json").write_text(json.dumps(a, indent=2) + "\n")
    print(dict(Counter(r["split"] for r in picks)), a)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("zip", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--redraw", action="store_true")
    args = p.parse_args()
    args.work.mkdir(exist_ok=True, parents=True)
    draw(list(rows(args.work / "eligible.csv")) if args.redraw else scan(args.zip, args.work), args.work)

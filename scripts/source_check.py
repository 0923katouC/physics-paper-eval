"""Verify v1 files and evidence-page locations when the local extraction is available."""
import argparse
from collections import Counter
from pathlib import Path
import json

from paper_eval.catalog import DATA, RESULTS, rows, file_hash
from paper_eval.matched import PATH
from paper_eval.tempering import VALID
from scripts.validate import verify


def check(root, *, sampling_only=False):
    verify()
    manifest = json.loads((DATA / "frame.json").read_text())
    if file_hash(root / "arxiv317.zip") != manifest["archive_sha256"]:
        raise ValueError("Unexpected snapshot")
    if file_hash(root / "real/eligible.csv") != manifest["eligible_sha256"]:
        raise ValueError("Unexpected original sampling frame")
    first = json.loads((DATA / "draw_hashes.json").read_text())
    second = json.loads((PATH / "draw.json").read_text())
    third = json.loads((VALID / "draw.json").read_text())
    for stage, index in (("real", first), ("matched", second), ("validation", third)):
        for stem in ("key", "cells"):
            key = stem + ".csv" if stage == "real" else stem
            if file_hash(root / stage / (stem + ".csv")) != index[key]:
                raise ValueError(f"New draw differs in {stage}/{stem}")
    for filename, target in (("candidate.csv", "eligible"), ("training.jsonl", "training")):
        if file_hash(root / "matched" / filename) != second[target]:
            raise ValueError(f"Training or candidate set differs in {filename}")
    print("Verified snapshot, training corpus, sampling frames and three draws")
    if sampling_only:
        return
    count, references = Counter(), 0
    for r in rows(RESULTS / "all_papers.csv"):
        stage = r["cohort"] if r["cohort"] in ("matched", "validation") else "real"
        f = root / stage / "pdf" / r["blind"]
        if file_hash(f.with_suffix(".pdf")) != r["pdf_sha256"]:
            raise ValueError(f'PDF changed for {r["blind"]}')
        count[stage] += 1
        if r["pages"]:
            pages = f.with_suffix(".txt").read_text(encoding="utf8").split("\f")
            for index in map(int, r["pages"].split(",")):
                if not 1 <= index <= len(pages) or not pages[index-1].strip():
                    raise ValueError(f'Missing text for {r["blind"]} page {index}')
                references += 1
    if count != Counter(real=781, matched=304, validation=204):
        raise ValueError(f"Incorrect PDF counts {count}")
    print(f"Verified {sum(count.values())} v1 checksums, {references} nonempty page references")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--sampling-only", action="store_true")
    a = p.parse_args()
    check(a.root, sampling_only=a.sampling_only)

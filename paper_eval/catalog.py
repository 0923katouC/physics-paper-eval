"""Frozen journal and primary-category definitions."""
import csv
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RESULTS = ROOT / "results"
SEED = "phys-eval-2026-12-v2"
with (DATA / "journals.tsv").open(encoding="utf8") as fp:
    CATALOG = {r["journal"]: r for r in csv.DictReader(fp, delimiter="\t")}
JOURNALS = sorted(CATALOG)
CLASS = {j: v["class"] for j, v in CATALOG.items()}
CLASS["OTHER"] = "OTHER"
REGEX = [(j, re.compile(CATALOG[j]["doi_regex"], re.I)) for j in JOURNALS]
EXCLUDE = re.compile(
    r"^(?:a\s+)?(?:reply|comment(?:s|ary)?\s+(?:on|to)|erratu[mn]|corrigendum|"
    r"correction\s+to|retraction|editorial|obituary|preface|foreword|addendum|"
    r"conference summary|proceedings of|review of|a review of)\b", re.I)
DOI = re.compile(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", re.I)


def identify(doi):
    for journal, rx in REGEX:
        if rx.match(doi):
            return journal
    return "OTHER"


def field(cat):
    if cat.startswith("astro-ph."):
        return "Astro"
    if cat == "gr-qc":
        return "GR"
    if cat.startswith("hep-"):
        return "HEP"
    if cat.startswith("nucl-"):
        return "Nuclear"
    if cat in ("quant-ph", "physics.optics", "physics.atom-ph", "physics.atm-clus", "physics.chem-ph"):
        return "Quantum"
    if cat in ("physics.flu-dyn", "physics.plasm-ph", "cond-mat.stat-mech", "cond-mat.soft") or cat.startswith("nlin."):
        return "Dynamics"
    if cat.startswith("cond-mat."):
        return "Matter"
    if cat == "math-ph":
        return "Math"
    if cat.startswith("physics."):
        return "Other"
    return None


def h(tag, key):
    return hashlib.sha256(f"{SEED}|{tag}|{key}".encode()).hexdigest()


def file_hash(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def rows(path):
    with open(path, newline="", encoding="utf8") as f:
        yield from csv.DictReader(f)


def write(path, records, columns=None):
    records = iter(records)
    first = next(records, None)
    if first is None and not columns:
        raise ValueError(f"Empty table {path}, specify columns")
    with open(path, "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=columns or list(first), lineterminator="\n")
        w.writeheader()
        if first is not None:
            w.writerow(first)
        w.writerows(records)


def quota():
    for j in JOURNALS:
        for cell in CATALOG[j]["quota"].split():
            group, n = cell.split(":")
            yield j, group, int(n)

"""New DOI-screened articles. Future venue labels stay in a local, separate directory."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from paper_eval.catalog import CLASS, DATA, RESULTS, ROOT, JOURNALS, file_hash, rows, write

SEED = "paired-physics-2026-12-22-r1"
HERE = Path(__file__).resolve().parent
TABLE = DATA / "paired"
OUT = RESULTS / "paired"
BATCHES = ("old", "new", "anchor")
LEVELS = {"2020":"fit", "2023":"holdout"}
SAME = {
    **{c:("PRD","JHEP","JCAP") for c in ("gr-qc","hep-ph","hep-th")},
    **{c:("ApJ","A&A","MNRAS") for c in ("astro-ph.CO","astro-ph.GA","astro-ph.HE")},
}


def engines():
    config=json.loads((TABLE/"readers.json").read_text(encoding="utf8"))
    if config["formal"] not in (["codex"],["codex","repeat"]):
        raise ValueError("Unexpected group of raters")
    return tuple(config["formal"])


def key(tag, value):
    return hashlib.sha256(f"{SEED}|{tag}|{value}".encode()).hexdigest()


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)+"\n",
                    encoding="utf8")


def quota(year):
    factor=2 if year=="2020" else 1
    for r in rows(HERE/"design.csv"):
        for part in ("AB", "C"):
            for x in r[part].split():
                j,n=x.split(":")
                assert CLASS[j] in part and int(n)%2==0
                yield "main",r["field"],r["category"],j,int(n)//factor
    for cat,journals in SAME.items():
        for j in journals:
            yield "scope","天文三刊" if cat.startswith("astro") else "物理三刊",cat,j,8//factor


def select(work, eligible):
    if file_hash(eligible) != json.loads((DATA/"frame.json").read_text())["eligible_sha256"]:
        raise ValueError("Draw requires the pinned arXiv v317 snapshot and original screen")
    old=list(rows(RESULTS/"all_papers.csv"))
    ids,dois=({r[k] for r in old} for k in ("id","doi"))
    pools=defaultdict(list)
    for r in rows(eligible):
        if r["year"] in LEVELS and r["id"] not in ids and r["doi"] not in dois:
            pools[r["year"],r["category"],r["journal"]].append(r)
    selected=[]
    cells=[]
    used=set()
    for year in LEVELS:
        for panel,group,cat,j,n in quota(year):
            pool=[r for r in pools[year,cat,j] if r["id"] not in used]
            pool.sort(key=lambda r:key(panel+"-draw",r["id"]))
            if len(pool)<n:
                raise ValueError(f"Not enough eligible papers in {year} {cat} {j}")
            cells.append(dict(year=year,panel=panel,field=group,category=cat,journal=j,
                              available=len(pool),n=n))
            for r in pool[:n]:
                i=r["id"]
                used.add(i)
                selected.append(dict(blind=key("article",i)[:12],id=i,year=year,split=LEVELS[year],
                                     panel=panel,field=group,category=cat,journal=j,position=CLASS[j],
                                     doi=r["doi"]))
    selected.sort(key=lambda r:r["blind"])
    assert len(selected)==936
    for k in ("blind","id","doi"):
        assert len({r[k] for r in selected})==936
    assert Counter((r["split"],r["panel"]) for r in selected)=={
        ("fit","main"):240,("holdout","main"):480,("fit","scope"):72,("holdout","scope"):144}
    assert {r["journal"] for r in selected}==set(JOURNALS)
    # A small supplemental body-text check is separate from the main test.
    deep=set()
    for group in sorted({r["field"] for r in selected if r["panel"]=="main"}):
        for kind in ("AB","C"):
            group_rows=[r for r in selected if r["split"]=="holdout" and r["field"]==group
                        and r["position"] in kind]
            deep.add(min(group_rows,key=lambda r:key("long-form",r["id"]))["blind"])
    assert len(deep)==24
    for r in selected:
        r["long_form"]=int(r["blind"] in deep)
    work.mkdir(parents=True,exist_ok=True)
    TABLE.mkdir(parents=True,exist_ok=True)
    write(work/"key.csv",selected)
    write(work/"cells.csv",cells)
    write(TABLE/"masked.csv",({"blind":r["blind"]} for r in selected))
    seal=dict(seed=SEED,n=len(selected),archive=file_hash(DATA/"frame.json"),
              design=file_hash(HERE/"design.csv"),key=file_hash(work/"key.csv"),
              cells=file_hash(work/"cells.csv"),masked=file_hash(TABLE/"masked.csv"))
    dest=TABLE/"draw.json"
    if dest.is_file() and json.loads(dest.read_text())!=seal:
        raise ValueError("Published selection does not match")
    save(dest,seal)
    print("Draw",seal)


def checked(work):
    seal=json.loads((TABLE/"draw.json").read_text())
    for n in ("key","cells"):
        if file_hash(work/(n+".csv"))!=seal[n]: raise ValueError("unexpected selection")
    return list(rows(work/"key.csv"))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("work",type=Path)
    p.add_argument("eligible",type=Path)
    a=p.parse_args()
    select(a.work,a.eligible)

"""Presentation, worksheet validation and exact restart boundaries. No target key."""
import argparse
import hashlib
import json
from pathlib import Path

from levels.design import DATA as BASE, ARMS, ROOMS
from levels.packets import reading_copy
from paired.draw import save
from paired.freeze import safe_csv
from paired.worksheet import decode
from paper_eval.catalog import ROOT, rows, file_hash
from paper_eval.score import LEAVES
from venue import DATA, PROMPT

SEED = "physics-venue-v22-r1"
GUIDE = ROOT/"paired/reading-instructions.zh.md"
SHEET = ROOT/"paired/worksheet.py"
FILES = ["rubric.txt", "guide.md", "read.py", "cards.jsonl"]


def code(stage, blind):
    return hashlib.sha256(f"{SEED}|{stage}|{blind}".encode()).hexdigest()


def manifest():
    m = {r["blind"]: r for r in rows(BASE/"packets.csv")}
    assert len(m) == 720
    return m


def ordered():
    return sorted(manifest(), key=lambda x: code("order", x))


def material(pack, blind, meta):
    src = pack/(blind+".json")
    assert file_hash(src) == meta["sha256_packet"]
    item = reading_copy(blind, json.loads(src.read_text(encoding="utf8")))
    assert set(item) == {"year", "items", "eligible"}
    return item


def preserve(path, obj):
    if path.exists():
        if obj != json.loads(path.read_text(encoding="utf8")):
            raise ValueError(f"Archived object differs: {path.name}")
    else:
        save(path, obj)


def assign(room, pack):
    room.mkdir(parents=True, exist_ok=True)
    if (room/"reviews.jsonl").exists():
        raise FileExistsError("Keep the previous work. Use a fresh room.")
    DATA.mkdir(exist_ok=True, parents=True)
    meta = manifest()
    (room/"rubric.txt").write_bytes(PROMPT.read_bytes())
    guide = GUIDE.read_text(encoding="utf8").replace(
        "长材料置于普通材料之后，按相同的七项独立评阅。", "本次只评 720 份相互混排的普通材料。")
    (room/"guide.md").write_text(guide, encoding="utf8")
    (room/"read.py").write_bytes(SHEET.read_bytes())
    previous = list(rows(BASE/"inputs.csv"))[0]
    assert file_hash(room/"guide.md") == previous["guide_sha256"]
    assert file_hash(room/"read.py") == previous["worksheet_sha256"]
    with (room/"cards.jsonl").open("w", encoding="utf8") as out:
        for b in ordered():
            packet = material(pack, b, meta[b])
            obj = dict(alias=code("alias", b)[:12], **packet)
            out.write(json.dumps(obj, sort_keys=True, ensure_ascii=False)+"\n")
    preserve(DATA/"input.json", dict(seed=SEED, n=len(meta),
             packets=file_hash(BASE/"packets.csv"), files={f:file_hash(room/f) for f in FILES}))
    print("v2.2 materials verified", file_hash(DATA/"input.json"))


def record(room):
    seal = json.loads((DATA/"input.json").read_text())
    assert seal["files"] == {f:file_hash(room/f) for f in FILES}
    assert seal["packets"] == file_hash(BASE/"packets.csv")
    assert seal["files"]["rubric.txt"] == file_hash(PROMPT)
    cards = [json.loads(s) for s in (room/"cards.jsonl").read_text(encoding="utf8").splitlines()]
    lines = (room/"reviews.jsonl").read_text(encoding="utf8").splitlines()
    meta = manifest()
    assert len(lines) == len(cards) == len(meta)
    table = []
    for i, (line,b) in enumerate(zip(lines, ordered(), strict=True), 1):
        r = json.loads(line)
        assert r["alias"] == cards[i-1]["alias"] == code("alias", b)[:12]
        values, refs = r["values"], r["refs"]
        assert r == decode(" ".join([str(i), r["task"], ",".join(map(str,values)) or "-",
                    ",".join(map(str,refs)) or "-", r["flag"], r["note"]]), cards, i)
        assert not any(t in r["note"] for t in ("@", "/Users/", "http://", "https://"))
        pages = sorted({int(meta[b]["pages"].split(",")[p-1]) for p in refs})
        table.append(dict(blind=b, alias=r["alias"], order=i, task=r["task"],
                    **dict(zip(LEAVES, values or [""]*7, strict=True)),
                    refs=",".join(map(str,refs)), pages=",".join(map(str,pages)),
                    flag=r["flag"].strip("-"), evidence=r["note"]))
    safe_csv(DATA/"ratings.csv", table)
    preserve(DATA/"review.json", dict(worksheet=file_hash(room/"reviews.jsonl"),
             ratings=file_hash(DATA/"ratings.csv"), n=len(table)))
    verify()


def verify():
    seal = json.loads((DATA/"review.json").read_text())
    assert file_hash(DATA/"ratings.csv") == seal["ratings"]
    assert file_hash(PROMPT) == json.loads((DATA/"input.json").read_text())["files"]["rubric.txt"]
    digest = hashlib.sha256()
    meta = manifest()
    for i, (r,b) in enumerate(zip(rows(DATA/"ratings.csv"), ordered(), strict=True), 1):
        assert r["blind"] == b and r["alias"] == code("alias",b)[:12] and int(r["order"]) == i
        refs = [int(u) for u in r["refs"].split(",") if u]
        pages = sorted({int(meta[b]["pages"].split(",")[p-1]) for p in refs})
        assert ",".join(map(str,pages)) == r["pages"]
        values = [int(r[k]) for k in LEAVES if r[k]]
        assert (r["task"] == "X" and not values and not refs) or (
            r["task"] in ("T","M","N","O","E","D") and refs and meta[b]["eligible"]=="1"
            and len(values)==7 and min(values)>=0 and max(values)<=100)
        orig = dict(n=i, alias=r["alias"], flag=r["flag"] or "-", values=values,
                    note=r["evidence"], task=r["task"], refs=refs)
        digest.update((json.dumps(orig,ensure_ascii=False,sort_keys=True)+"\n").encode())
    assert seal["worksheet"] == digest.hexdigest()
    print("Reconstructed full v2.2 worksheet", seal["n"])


def boundary(backup):
    result = {}
    for a,room,n in zip(ARMS, ROOMS, (96,104,368), strict=True):
        p = backup/(room+"-partial.jsonl")
        assert len(p.read_bytes().splitlines()) == n
        result[a] = dict(rows=n, sha256=file_hash(p))
    preserve(DATA/"restart.json", result)


def verify_prefixes():
    info = json.loads((DATA/"restart.json").read_text())
    for a in ARMS:
        part = [r for r in rows(BASE/"ratings.csv") if r["arm"]==a][:info[a]["rows"]]
        d = hashlib.sha256()
        for i,r in enumerate(part,1):
            assert int(r["order"])==i
            v = [int(r[k]) for k in LEAVES if r[k]]
            if a=="level":
                v = [int(x) for x in r["levels"].split(",") if x]
            obj = dict(n=i, alias=r["alias"], flag=r["flag"] or "-", values=v, task=r["task"],
                       refs=[int(z) for z in r["refs"].split(",") if z], note=r["evidence"])
            d.update((json.dumps(obj, ensure_ascii=False,sort_keys=True)+"\n").encode())
        assert d.hexdigest()==info[a]["sha256"]
    print("All 568 pre-interruption decisions unchanged")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("assign","boundary","record","verify"))
    p.add_argument("room", nargs="?", type=Path)
    p.add_argument("--pack", type=Path)
    a=p.parse_args()
    if a.action=="assign": assign(a.room, a.pack)
    elif a.action=="boundary": boundary(a.room)
    elif a.action=="record": record(a.room)
    else:
        verify()
        verify_prefixes()

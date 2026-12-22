"""Disjoint reading directories. No initial or outcome labels in the grading console."""
import argparse
import json
from pathlib import Path
from shutil import copyfile

from paired.draw import TABLE, BATCHES, HERE, key, save
from paired.prompt import inputs, ORIGINAL, PUBLISHED, ANCHOR
from paper_eval.catalog import rows, file_hash, write
from paper_eval.score import LEAVES

GROUPS=("juniper","jasper","willow")
ENGINE = "codex"


def folders(engine):
    if engine=="repeat": return ("citrus","cedar","indigo")
    return GROUPS


def anonymous(order, code):
    return key(f"{order}-anonymous",code)[:12]


def sequence(order, codes):
    # A fixed permutation is used for each arm, extended input only after the initial ratings.
    return sorted(codes, key=lambda c:(int(c.endswith("-long")),key(order+"-order",c)))


def prepare(root,pack,old,engine=ENGINE,public_copy=False):
    if public_copy:
        if old is not None:
            raise ValueError("Choose either the original prompt or the public copy")
        files={"old":ORIGINAL,"new":PUBLISHED,"anchor":ANCHOR}
    else:
        if old is None:
            raise ValueError("Pass --old for the original experiment or --public-copy for a new assessment")
        files=inputs(old)
    manifest=json.loads((pack/"index.json").read_text())
    assert len(manifest)==960
    bycode={r["code"]:r["sha256_packet"] for r in rows(TABLE/"packets.csv")}
    assert manifest==bycode
    for name,g in zip(BATCHES,folders(engine)):
        target=root/g
        target.mkdir(parents=True,exist_ok=True)
        order=engine+"-"+name
        if (target/"reviews.jsonl").exists(): raise ValueError("Reviews already exist")
        copyfile(files[name],target/"rubric.txt")
        copyfile(HERE/"worksheet.py",target/"read.py")
        copyfile(HERE/"reading-instructions.zh.md",target/"guide.md")
        with (target/"cards.jsonl").open("w",encoding="utf8") as fp:
            for code in sequence(order,list(manifest)):
                path=pack/(code+".json")
                assert file_hash(path)==manifest[code]
                packet=json.loads(path.read_text(encoding="utf8"))
                fp.write(json.dumps(dict(alias=anonymous(order,code),**packet),
                                    ensure_ascii=False,sort_keys=True)+"\n")
        print(name,g,file_hash(target/"rubric.txt"),file_hash(target/"cards.jsonl"))


def record(root,engine=ENGINE):
    book={r["code"]:r for r in rows(TABLE/"packets.csv")}
    data=[]
    info={}
    for name,g in zip(BATCHES,folders(engine)):
        order=engine+"-"+name
        d=root/g
        reviews=d/"reviews.jsonl"
        codes=sequence(order,list(book))
        read=[json.loads(line) for line in reviews.read_text(encoding="utf8").splitlines()]
        assert len(read)==len(codes)==960
        for i,(code,r) in enumerate(zip(codes,read),1):
            meta=book[code]
            assert r["n"]==i and r["alias"]==anonymous(order,code)
            ok=r["task"]!="X"
            ids=r["refs"]
            assert (ok and bool(ids) and len(r["values"])==7) or (not ok and not r["values"] and not ids)
            assert all(type(v) is int and 0<=v<=100 for v in r["values"])
            assert r["flag"] in ("-","L","R") and r["task"] in ("T","M","N","O","E","D","X")
            assert all(1<=n<=int(meta["fragments"]) for n in ids)
            assert not ok or meta["eligible"]=="1"
            used=sorted({int(meta["pages"].split(",")[k-1]) for k in ids})
            note=r["note"].strip().replace("\n"," ")
            if note[:1] in ("=","+","-","@"):
                note="'"+note
            assert "@" not in note and "/Users/" not in note
            data.append(dict(reader=engine,arm=name,code=code,alias=r["alias"],order=i,
                             task=r["task"],**dict(zip(LEAVES,r["values"] or [""]*7)),refs=",".join(map(str,ids)),
                             pages=",".join(map(str,used)),flag=r["flag"] if r["flag"]!="-" else "",
                             evidence=note))
        info[name]=dict(prompt_sha256=file_hash(d/"rubric.txt"),input_sha256=file_hash(d/"cards.jsonl"),
                        output_sha256=file_hash(reviews),n=len(read))
    dest=TABLE/(engine+"_ratings.csv")
    write(dest,data)
    save(TABLE/(engine+"_review.json"),dict(arms=info,sha256=file_hash(dest)))
    print("Recorded",len(data),file_hash(dest))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=["prepare","record"])
    p.add_argument("root",type=Path)
    p.add_argument("--pack",type=Path)
    p.add_argument("--old",type=Path)
    p.add_argument("--engine",default=ENGINE,choices=["codex","repeat","mlx"])
    p.add_argument("--public-copy",action="store_true",help="New review without the personal background paragraph")
    a=p.parse_args()
    if a.stage=="prepare":prepare(a.root,a.pack,a.old,a.engine,a.public_copy)
    else:record(a.root,a.engine)

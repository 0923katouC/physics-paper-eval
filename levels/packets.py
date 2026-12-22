"""Use exactly the same masked excerpt extraction for the unseen grade-first test."""
import argparse
from collections import Counter
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import re
from zipfile import ZipFile

from paired.evidence import pool,short,save,TRACE,usable,identity
from paired.draw import HERE as PAIRED
from paper_eval.catalog import ROOT,rows,write,file_hash
from paired.prompt import inputs
from levels.design import DATA,ARMS,ROOMS,key,DRAFT,h,document


def index(work,archive):
    assert file_hash(archive)==json.loads((ROOT/"data/frame.json").read_text())["archive_sha256"]
    ids={r["id"]:r["blind"] for r in key(work)}
    out={}
    with ZipFile(archive) as z,z.open("arxiv-metadata-oai-snapshot.json") as f:
        for s in f:
            m=re.search(rb'"id"\s*:\s*"((?:20|22)\d\d\.\d{5})"',s[:80])
            if not m or m[1].decode() not in ids:continue
            r=json.loads(s)
            out[ids[r["id"]]]=dict(title=" ".join(r["title"].split()),
                        names=[a[0] for a in r["authors_parsed"] if a and len(a[0])>=3],
                        date=parsedate_to_datetime(r["versions"][0]["created"]).date().isoformat())
    assert len(out)==720
    save(work/"mask_only.json",out)
    print("Indexed authors and dates for source masking only",len(out))


def build(work,pack):
    meta=json.loads((work/"mask_only.json").read_text())
    originals={r["code"]:r for r in rows(ROOT/"data/paired/packets.csv")}
    pack.mkdir(exist_ok=True,parents=True)
    manifest=[]
    screening=[]
    for r in key(work):
        b=r["blind"]
        stem=work/"pdf"/b
        txt=stem.with_suffix(".txt")
        pdf=stem.with_suffix(".pdf")
        raw=txt.read_text(encoding="utf8") if txt.exists() else ""
        candidates,sections=pool(raw,meta[b])
        parts=short(candidates,sections)
        enough=len(parts)>=4 and any(page>1 for page,line in parts)
        guard=identity(meta[b])
        pages=raw.split("\f")
        for page,line in parts:
            assert usable(line,*guard)
            assert pages[page-1].strip()
        card=dict(year=meta[b]["date"][:4],items=[s for p,s in parts],eligible=enough)
        path=pack/(b+".json")
        save(path,card)
        digest=file_hash(path)
        pdigest=file_hash(pdf) if pdf.exists() else ""
        if r["year"]=="2020":
            assert digest==originals[b]["sha256_packet"] and pdigest==originals[b]["sha256_pdf"]
        manifest.append(dict(blind=b,sha256_pdf=pdigest,sha256_packet=digest,
                chars=sum(len(t) for p,t in parts),fragments=len(parts),
                pages=",".join(str(p) for p,t in parts),eligible=int(enough)))
        screening.append(dict(blind=b,first_date=meta[b]["date"],page1=int(bool(TRACE.search(raw.split("\f")[0])))))
    hashes=[m["sha256_pdf"] for m in manifest if m["sha256_pdf"]]
    assert len(set(hashes))==len(hashes)
    write(DATA/"packets.csv",manifest)
    write(work/"date_check.csv",screening)
    print("Acquired",len(hashes),"matched 240 calibration texts and rebuilt 480 new test packets",
          Counter(k["fragments"] for k in manifest),file_hash(DATA/"packets.csv"))


def order(arm,codes):
    return sorted(codes,key=lambda c:h("order-"+arm,c))


def alias(arm,b):
    return h("reader-"+arm,b)[:12]


REDACTIONS={"1acb88e81564","3dc7a4c6ac13","a98de180a9a4","df0fe3b63045","dfbd2cc5c69f",
            "f5005e24c976","8b09ea43cc2f","9820edc87444","04c8755a2dd3"}


def reading_copy(b,card):
    """Strip the residual address/name only from the pre-review presentation copy."""
    if b not in REDACTIONS:return card
    lines=card["items"][:]
    if b=="04c8755a2dd3":
        lines[9]=re.sub(r" \(program ID:[^)]*\)", "", lines[9])
    elif b=="9820edc87444":
        lines[0]=lines[0][lines[0].index("In this work,"):]
    else:
        lines[0]=lines[0].split("[ref] ",1)[1]
    assert lines!=card["items"] and all(lines)
    return dict(card,items=lines)


def assign(root,pack,old):
    files=inputs(old)
    files["level"]=DRAFT
    assert DRAFT.read_text(encoding="utf8")==document()
    assert file_hash(DRAFT)==json.loads((DATA/"draw.json").read_text())["prompt"]
    manifest={r["blind"]:r for r in rows(DATA/"packets.csv")}
    assert len(manifest)==720
    records=[]
    seen=set()
    for a,room in zip(ARMS,ROOMS,strict=True):
        d=root/room
        d.mkdir(exist_ok=True,parents=True)
        if (d/"reviews.jsonl").exists():raise FileExistsError("Existing reviews must be kept")
        (d/"rubric.txt").write_bytes(files[a].read_bytes())
        guide=(PAIRED/"reading-instructions.zh.md").read_text(encoding="utf8")
        code=(PAIRED/"worksheet.py").read_text(encoding="utf8")
        guide=guide.replace("长材料置于普通材料之后，按相同的七项独立评阅。","本次只评 720 份相互混排的普通材料。")
        if a=="level":
            guide=guide.replace("独立给整数","独立给等级").replace("各自为 0 至 100 的整数","各自只写 0 至 6 的整数等级。不得直接填百分制数字。由汇总程序按完整提示词第 7.1 节的固定转换表换算")
            guide=guide.replace("七个逗号分隔的整数","七个逗号分隔的等级")
            code=code.replace("max(score)>100","max(score)>6").replace("between 0 and 100","between 0 and 6")
        (d/"guide.md").write_text(guide,encoding="utf8")
        (d/"read.py").write_text(code,encoding="utf8")
        with (d/"cards.jsonl").open("w",encoding="utf8") as f:
            for b in order(a,manifest):
                t=pack/(b+".json")
                assert file_hash(t)==manifest[b]["sha256_packet"]
                v=alias(a,b)
                assert v not in seen
                seen.add(v)
                p=reading_copy(b,json.loads(t.read_text(encoding="utf8")))
                assert set(p)=={"year","items","eligible"}
                f.write(json.dumps(dict(alias=v,**p),ensure_ascii=False,sort_keys=True)+"\n")
        records.append(dict(arm=a,n=len(manifest),prompt_sha256=file_hash(d/"rubric.txt"),
                        input_sha256=file_hash(d/"cards.jsonl"),guide_sha256=file_hash(d/"guide.md"),
                        worksheet_sha256=file_hash(d/"read.py")))
    write(DATA/"inputs.csv",records)
    print("Independent assigned records",len(seen),file_hash(DATA/"inputs.csv"))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("step",choices=["index","build","assign"])
    p.add_argument("--work",type=Path)
    p.add_argument("--archive",type=Path)
    p.add_argument("--pack",type=Path)
    p.add_argument("--old",type=Path)
    p.add_argument("--readers",type=Path)
    a=p.parse_args()
    if a.step=="index":index(a.work,a.archive)
    elif a.step=="build":build(a.work,a.pack)
    else:assign(a.readers,a.pack,a.old)

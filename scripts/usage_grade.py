"""Validate a manually read sheet (line, code, evidence pages, decision) before score lookup."""
import argparse
from pathlib import Path
from paper_eval.catalog import DATA, RESULTS, rows, write, file_hash
from scripts.usage_pairs import path

PAIR_HASH = "a3358623c0343f509fa7247d1851396465451b89bd9399376dcfd88053f662d7"


def verify_pages(root, labels):
    assert file_hash(DATA/"usage_pairs.csv")==PAIR_HASH
    pairs=list(rows(DATA/"usage_pairs.csv"))
    meta={r["id"]:{k:r[k] for k in ("cohort","blind","pdf_sha256")} for r in rows(RESULTS/"all_papers.csv")}
    n=0
    for pair, label in zip(pairs, labels, strict=True):
        assert label["pair"]==pair["pair"] and label["code"] in ("U","T","B","X","F")
        assert len(label["reason"])>=8 and label["reason"][0] not in "=+-@"
        dest=meta[pair["later"]]
        txt=path(root,dest)
        assert file_hash(txt.with_suffix(".pdf"))==dest["pdf_sha256"]
        pg=txt.read_text(encoding="utf8").split("\f")
        if label["code"] not in ("X","F"):
            assert label["pages"]
        for page in filter(bool,label["pages"].split(",")):
            assert 1<=int(page)<=len(pg) and pg[int(page)-1].strip()
            n+=1
    print("Later-paper references checked",len(pairs),"body page locations",n)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--sheet",type=Path)
    a=p.parse_args()
    dest=DATA/"usage_labels.csv"
    if a.sheet:
        if dest.exists():
            raise ValueError("Original annotations are already published")
        pairs=list(rows(DATA/"usage_pairs.csv"))
        labels=[]
        for i,line in enumerate(a.sheet.read_text(encoding="utf8").splitlines(),1):
            num,code,pages,reason=line.split(maxsplit=3)
            assert i==int(num)
            labels.append(dict(pair=pairs[i-1]["pair"],code=code,pages="" if pages=="-" else pages,reason=reason))
        verify_pages(a.root,labels)
        write(dest,labels)
    else:
        verify_pages(a.root,list(rows(dest)))
    print(file_hash(dest))

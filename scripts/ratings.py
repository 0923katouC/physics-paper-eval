"""Encode a local review worksheet into an auditable, anonymized table.

Whitespace-separated lines: row task scores pages note [flag]
1 T 80,78,85,74,82,88,84 4,6 结论及限制
2 X - - 未取得正文
Task codes T/M/N/O/E/D/X = theory, method, numerics, observation, experiment,
data product, abstention. Flag R indicates recognition, L direct leakage.
"""
import argparse
import json
from pathlib import Path
import re
from paper_eval.catalog import DATA, rows, write
from paper_eval.score import LEAVES, panel

TASKS = dict(T="理论", M="方法", N="数值", O="观测", E="实验", D="数据", X="弃评")


def parse(line, blind_ids, work):
    index, task, values, pages, note, *flag = line.strip().split()
    n = int(index)
    if not (1 <= n <= len(blind_ids)) or flag not in [[],["R"],["L"]]:
        raise ValueError(line)
    key = blind_ids[n-1]["blind"]
    txt = work / "pdf" / (key+".txt")
    stamp = txt.with_suffix(".json")
    manifest = json.loads(stamp.read_text()) if stamp.exists() else {}
    if task == "X":
        assert values == pages == "-"
        items = dict.fromkeys(LEAVES, "")
        pages = ""
    else:
        nums = values.split(",") if "," in values else re.findall(r"\d\d", values)
        if len(nums)!=7 or ("," not in values and len(values)!=14):
            raise ValueError(line)
        items = dict(zip(LEAVES,map(int,nums)))
        panel(items)
        raw = txt.read_text()
        last = len(raw.rstrip("\f").split("\f"))
        if not all(1 <= int(p) <= last for p in pages.split(",")):
            raise ValueError(f"{line} page count {last}")
    if len(note)<4 or note[0] in "=+-@":
        raise ValueError(line)
    return n,dict(blind=key,task=TASKS[task],pages=pages,**items,evidence=note,
                  flag=flag[0] if flag else "",pdf_sha256=manifest.get("sha256",""))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("worksheet",type=Path)
    p.add_argument("--publish",action="store_true")
    a=p.parse_args()
    ids=list(rows(DATA/"blind_ids.csv"))
    records={}
    for line in a.worksheet.read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        i,r=parse(line,ids,a.work)
        if i in records:
            raise ValueError(f"Duplicate review {i}")
        records[i]=r
    missing = sorted(set(range(1,len(ids)+1))-set(records))
    print(f"{len(records)} reviewed; {len(missing)} missing; next {missing[:4]}")
    if a.publish:
        if missing:
            raise ValueError("incomplete ratings")
        write(DATA/"ratings.csv", [records[i] for i in sorted(records)])


if __name__ == "__main__":
    main()

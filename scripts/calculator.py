"""Compile a standalone calculator. No external scripts, data calls or cookies."""
import json
from pathlib import Path

from paper_eval.catalog import CLASS, DATA, RESULTS, ROOT, field, rows
from paper_eval.score import LEAVES, RULES


def build(out):
    model=json.loads((RESULTS/"fit.json").read_text())
    scores={r["blind"]:r for r in rows(DATA/"ratings.csv")}
    records=[]
    for r in rows(RESULTS/"cases_verified.csv"):
        r["values"]=[scores[r["blind"]][k] for k in LEAVES]
        records.append(r)
    fields={c:field(c) for c in sorted(set(model["population"]["by_category"]) |
                                      {r["category"] for r in records})}
    obj=dict(model=model,classes=CLASS,fields=fields,leaves=LEAVES,rules=RULES,records=records)
    data=json.dumps(obj,separators=(",",":"),ensure_ascii=False,allow_nan=False).replace("<","\\u003c")
    page=Path(__file__).with_name("calculator.template.html").read_text(encoding="utf8")
    assert page.count("__PAYLOAD__")==1
    out.write_text(page.replace("__PAYLOAD__",data),encoding="utf8")


if __name__=="__main__":
    build(ROOT/"calculator.html")

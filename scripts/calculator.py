"""Compile a standalone calculator. No external scripts, data calls or cookies."""
import json
from pathlib import Path

from paper_eval.catalog import CLASS, DATA, RESULTS, ROOT, field, rows
from paper_eval.score import LEAVES, RULES
from paper_eval.matched import PATH, OUT, SPELL, OMIT, PHYS, journal_scores
from paper_eval.tempering import REPORT, VALID
from paper_eval.model import add_scores


def build(out):
    model=json.loads((RESULTS/"fit.json").read_text())
    scores={r["blind"]:r for r in rows(DATA/"ratings.csv")}
    records=[]
    for r in rows(RESULTS/"cases_verified.csv"):
        r["values"]=[scores[r["blind"]][k] for k in LEAVES]
        if not r["q"]:
            r["exact"]="skip"
        records.append(r)
    fields={c:field(c) for c in sorted(set(model["population"]["by_category"]) |
                                      {r["category"] for r in records})}
    train=[add_scores({**r,**scores[r["blind"]]}) for r in rows(DATA/"train.csv") if scores[r["blind"]]["S"]]
    topic=json.loads((OUT/"topics.json").read_text())
    strengths=json.loads((REPORT/"strengths.json").read_text())
    notes={}
    repairs={r["id"]:r["verified_doi"] for r in rows(PATH/"doi_repairs.csv")}
    for cohort,source,folder,model_name in (("matched",OUT,PATH,"joint"),("validation",REPORT,VALID,"calibrated")):
        term_counts={v["blind"]:v["words"] for v in json.loads((folder/"queries.json").read_text())}
        for r in rows(source/"cases.csv"):
            first=r[model_name+"_top"]
            row={k:r[k] for k in ("blind","id","category","task","pages","evidence","journal","flag","q","doi")}
            row.update(split=cohort,values=[r[k] for k in LEAVES],first=first,first_prob=r[model_name+"_prob"],
                       exact=str(int(first==r["journal"])) if r["q"] else "skip",q_adj=r["adjusted"],
                       words=term_counts[r["blind"]],doi=repairs.get(r["id"],r["doi"]))
            records.append(row)
    for r in rows(REPORT/"metrics.csv"):
        if r["sample"] in ("physics","astronomy") and r["arm"]=="calibrated":
            notes[r["sample"]]=(f'2026 年同分类等额抽样，{"高能与引力" if r["sample"]=="physics" else "天文"}组'
                                f'四刊校准首选命中 {r["correct"]}/{r["n"]}。只对四刊等先验的比较有意义。')
    pairs={r["pair"]:r for r in rows(RESULTS/"pairs.csv")}
    obj=dict(model=model,pairs=pairs,classes=CLASS,fields=fields,leaves=LEAVES,rules=RULES,records=records,
             topics=topic,four=journal_scores(train,model),spell=SPELL,omit=OMIT.pattern,phys=PHYS,note=notes,strengths=strengths)
    data=json.dumps(obj,separators=(",",":"),ensure_ascii=False,allow_nan=False).replace("<","\\u003c")
    page=Path(__file__).with_name("calculator.template.html").read_text(encoding="utf8")
    assert page.count("__PAYLOAD__")==1
    out.write_text(page.replace("__PAYLOAD__",data),encoding="utf8")


if __name__=="__main__":
    build(ROOT/"calculator.html")

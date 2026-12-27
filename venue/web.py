"""Build a single local tool. It does not read the PDF corpus or any remote assets."""
import argparse
import base64
import json
from pathlib import Path

from paper_eval.catalog import ROOT, CLASS, rows, file_hash
from paper_eval.score import LEAVES, RULES
from venue import HERE, OUT, PROMPT
from venue.text import COEFFICIENTS, FIELDS
from venue.use import RISK
from venue.prompt import build as standalone, DEST

FILE=ROOT/"venue-calculator.html"


def render(model,cases,metrics,output):
    cfg=dict(fields=FIELDS,classes={k:v for k,v in CLASS.items() if v in {"A","B","C"}},
             labels={k:RULES["labels"][k] for k in LEAVES},
             keys=list(LEAVES),w=[RULES["v1"][k] for k in LEAVES],
             parameters=model,metrics=metrics,cases=cases,
             prompt=PROMPT.read_text(encoding="utf8"),updated=standalone(model),risk=RISK.pattern.removeprefix("(?i)"))
    base=(HERE/"tool.html").read_text(encoding="utf8")
    raw=json.dumps(cfg,ensure_ascii=False,separators=(",",":"),allow_nan=False)
    raw=raw.replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    lex=base64.b64encode(COEFFICIENTS.read_bytes()).decode("ascii")
    code=(HERE/"tool.js").read_text(encoding="utf8")
    assert "</script" not in code and "</script" not in raw
    assert all(base.count(k)==1 for k in ("%%CONFIG%%","%%CODE%%","%%GZ%%"))
    output.write_text(base.replace("%%GZ%%",lex).replace("%%CODE%%",code).replace("%%CONFIG%%",raw),
                      encoding="utf8")
    print("Offline calculator",output.name,output.stat().st_size,file_hash(output))


def build(output):
    from venue.freeze import verify
    verify()
    model=json.loads((OUT/"model.json").read_text())
    metrics=[{k:r[k] for k in ("sample","field","method","n","correct","first","high_n","high_correct",
                                  "loss","within_auc","venue_loss")} for r in rows(OUT/"metrics.csv")
             if r["sample"] in ("rated","field") and r["method"] in ("v22","combined","scores","scope")]
    data=[]
    for r in rows(OUT/"papers.csv"):
        assert r["v1_url"]=="https://arxiv.org/pdf/"+r["id"]+"v1"
        assert r["doi_url"].startswith("https://doi.org/10.")
        data.append({k:r[k] for k in ("id","journal","category","q","v22_p_AB","combined_p_AB","group_change",
                     "venue_change","combined_first","v22_first","pages","evidence","flag","v1_url","doi_url",
                     "combined_correct","combined_exact","strict",*LEAVES)})
    assert DEST.read_text(encoding="utf8")==standalone(model)
    assert len(data)==480 and len(metrics)==52
    assert sum(t["q"]!="" for t in data)==int(next(r["n"] for r in metrics if r["sample"]=="rated"))
    render(model,data,metrics,output)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",default=FILE,type=Path)
    build(p.parse_args().out)

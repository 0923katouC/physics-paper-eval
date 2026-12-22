"""Build a single offline file using published model parameters and testing records."""
from pathlib import Path
import json
import argparse
import re

from paired.draw import OUT,ROOT,BATCHES,HERE,engines
from paper_eval.catalog import rows, CLASS
from paper_eval.score import RULES, LEAVES
from levels.design import ARMS, OUT as LEVEL_RESULTS, SCORES

FIELDS=list(dict.fromkeys(r["field"] for r in rows(HERE/"design.csv")))


def dataset(folder,reader,check=True):
    extended=reader=="levels"
    arms=ARMS if extended else BATCHES
    base=folder if extended else folder/reader
    models=json.loads((base/"models.json").read_text())
    model={k:{item:models[k][item] for item in ("score","reference")} for k in arms}
    records=[]
    src=folder/("papers.csv" if extended else reader+"_papers.csv")
    for row in rows(src):
        if row["split"]!="holdout":continue
        entry={k:row[k] for k in ("id","panel","field","category","journal","position","clean","doi_url","v1_url")}
        for arm in arms:
            entry[arm]={k:row[arm+"_"+k] for k in ("q","pages","flag","evidence","first","first_p","p_AB")}
            entry[arm]["values"]=[row[arm+"_"+k] for k in LEAVES]
            if arm=="level":
                entry[arm]["values"]=row["grades"].split(",") if row["grades"] else [""]*7
        records.append(entry)
    assert len(records)==(480 if extended else 624)
    if check:
        assert folder.resolve()==(LEVEL_RESULTS if extended else OUT).resolve()
        assert all(re.fullmatch((r"22" if extended else r"23")+r"\d{2}\.\d{5}",r["id"]) for r in records)
        assert all(r["v1_url"]=="https://arxiv.org/pdf/"+r["id"]+"v1" for r in records)
        assert all(r["doi_url"].startswith("https://doi.org/10.") for r in records)
    info=[r for r in rows(folder/"metrics.csv") if (extended or r["reader"]==reader) and r["arm"] in arms
          and r["sample"] in ("common","field")]
    dist=[r for r in rows(folder/"distribution.csv") if (extended or r["reader"]==reader) and r["by"]=="journal"]
    scope=[] if extended else [r for r in rows(folder/"scope.csv") if r["reader"]==reader
                               and r["group"] in ("物理三刊","天文三刊")]
    images={}
    for name in ("fields","distributions","journals"):
        svg=folder/"figures" if extended else folder/"figures"/reader
        doc=(svg/(name+".svg")).read_text(encoding="utf8")
        images[name]=doc[doc.index("<svg"):]
    return dict(arms=arms,models=model,records=records,metrics=info,dist=dist,scope=scope,images=images)


def build(source,dest,levels=LEVEL_RESULTS):
    data=dict(labels=CLASS,fields=FIELDS,arms=BATCHES,leaves=LEAVES,weights=RULES,grades=SCORES)
    release=dest.resolve().parent==ROOT
    for family in engines():
        data[family]=dataset(source,family,release)
    if (levels/"papers.csv").is_file():
        data["levels"]=dataset(levels,"levels",release)
    raw=json.dumps(data,separators=(",",":"),ensure_ascii=False,allow_nan=False).replace("<","\\u003c")
    template=(HERE/"interactive.template.html").read_text(encoding="utf8")
    if "repeat" not in data:
        template=template.replace('<option value="repeat">2023 · 独立重评</option>',"")
    if "levels" not in data:
        template=template.replace('<option value="levels">2022 · 物理成果分级</option>',"")
    assert template.count("__REVIEW_DATA__")==1
    dest.write_text(template.replace("__REVIEW_DATA__",raw),encoding="utf8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=OUT)
    p.add_argument("--levels",type=Path,default=LEVEL_RESULTS)
    p.add_argument("--dest",type=Path,default=ROOT/"paired-comparison.html")
    a=p.parse_args()
    build(a.root,a.dest,a.levels)

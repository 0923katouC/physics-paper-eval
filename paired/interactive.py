"""Build a network-free, single-file companion for the paired release."""
from pathlib import Path
import json
import argparse
import re

from paired.draw import OUT,ROOT,BATCHES,HERE,engines
from paper_eval.catalog import rows, CLASS
from paper_eval.score import RULES, LEAVES
FIELDS=list(dict.fromkeys(r["field"] for r in rows(HERE/"design.csv")))


def build(source,dest):
    def load(name):
        return list(rows(source/(name+".csv")))
    data=dict(labels=CLASS,fields=FIELDS,arms=BATCHES,leaves=LEAVES,weights=RULES)
    for family in engines():
        models=json.loads((source/family/"models.json").read_text())
        m={k:{item:models[k][item] for item in ("score","reference","scope")} for k in BATCHES}
        records=[]
        for row in load(family+"_papers"):
            if row["split"]!="holdout":continue
            entry={k:row[k] for k in ("id","panel","field","category","journal","position","clean","doi_url","v1_url")}
            for arm in BATCHES:
                entry[arm]={k:row[arm+"_"+k] for k in ("q","pages","flag","evidence","first","first_p","p_AB")}
                entry[arm]["values"]=[row[arm+"_"+k] for k in LEAVES]
            records.append(entry)
        assert len(records)==624
        if dest.resolve().parent==ROOT:
            assert source.resolve()==OUT.resolve()
            assert all(re.fullmatch(r"23\d{2}\.\d{5}",r["id"]) for r in records)
            assert all(r["v1_url"]=="https://arxiv.org/pdf/"+r["id"]+"v1" for r in records)
            assert all(r["doi_url"].startswith("https://doi.org/10.") for r in records)
        info=[r for r in load("metrics") if r["reader"]==family and r["arm"] in BATCHES
              and r["sample"] in ("common","field")]
        dist=[r for r in load("distribution") if r["reader"]==family and r["by"]=="journal"]
        scope=[r for r in load("scope") if r["reader"]==family and r["group"] in ("物理三刊","天文三刊")]
        images={}
        for name in ("fields","distributions","journals"):
            content=(source/"figures"/family/(name+".svg")).read_text()
            images[name]=content[content.index("<svg"):]
        data[family]=dict(models=m,records=records,metrics=info,dist=dist,scope=scope,images=images)
    raw=json.dumps(data,separators=(",",":"),ensure_ascii=False,allow_nan=False).replace("<","\\u003c")
    template=(HERE/"interactive.template.html").read_text(encoding="utf8")
    if len(engines())==1:
        template=template.replace('<option value="repeat">独立重评</option>',"")
        template=template.replace('id="readerLabel"', 'id="readerLabel" hidden')
    assert template.count("__REVIEW_DATA__")==1
    dest.write_text(template.replace("__REVIEW_DATA__",raw),encoding="utf8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=OUT)
    p.add_argument("--dest",type=Path,default=ROOT/"paired-comparison.html")
    a=p.parse_args()
    build(a.root,a.dest)

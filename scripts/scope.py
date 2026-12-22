"""Run an equal-prior comparison on a masked English excerpt."""
import argparse
from collections import Counter
import json
from pathlib import Path

from paper_eval.catalog import RESULTS,field
from paper_eval.matched import OUT,PHYS,POOLS,tokens,classify
from paper_eval.tempering import REPORT,temper
from paper_eval.model import adjusted,rank
from paper_eval.score import LEAVES,panel


def read_model():
    return json.loads((OUT/"fit.json").read_text()),json.loads((OUT/"topics.json").read_text())


def forecast(cat,scores,excerpt):
    fit,topics=read_model()
    if cat not in POOLS:
        raise ValueError("No matched data for this category")
    if len(scores)!=7:
        raise ValueError("Seven component scores required")
    x=panel(dict(zip(LEAVES,scores)))
    q=adjusted(x,field(cat),fit["offsets"])
    words=Counter(k for k in tokens(excerpt) if k in topics[cat]["terms"])
    if not words:
        raise ValueError("No English content terms found in this excerpt")
    pred=classify(cat,words,q,fit,topics)
    group="physics" if cat in PHYS else "astronomy"
    weights=json.loads((REPORT/"strengths.json").read_text())[group]
    pred["calibrated"]=temper(pred,weights)
    warnings=[]
    if len(words)<8:
        warnings.append("主题词过少，结果不稳定")
    lo,hi=json.loads((RESULTS/'fit.json').read_text())['ll']['norm']['span']
    if not lo<=q<=hi:
        warnings.append("超出分数模型的总体训练区间")
    return dict(category=cat,q=x,q_adj=q,matched_terms=sum(words.values()),distinct=len(words),
                candidates=list(POOLS[cat]),strengths=weights,warnings=warnings,p=pred,first=rank(pred["calibrated"],1)[0],
                reference="给定主分类且限定四刊等先验，不能解读为投稿录用率。")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("category",choices=tuple(POOLS))
    p.add_argument("excerpt",type=Path)
    p.add_argument("scores",nargs=7,type=int,help="S I2 I3 I4 V D P")
    a=p.parse_args()
    print(json.dumps(forecast(a.category,a.scores,a.excerpt.read_text(encoding="utf8")),
                     indent=2,ensure_ascii=False))

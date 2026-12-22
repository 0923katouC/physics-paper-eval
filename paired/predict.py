"""Translate a complete seven-component excerpt rating using one matching calibration."""
import argparse
from bisect import bisect_left, bisect_right
import json
from statistics import median

from paired.draw import OUT,BATCHES,SAME
from paired.model import VARIANTS,chance,scope_probs
from paper_eval.score import LEAVES,panel


def estimate(scores,reader,arm,category=None):
    if arm not in BATCHES or reader not in ("codex","mlx"):
        raise ValueError("Unknown reader or rubric")
    if len(scores)!=7 or any(type(k)!=int or not 0<=k<=100 for k in scores):
        raise ValueError("All seven excerpt scores must be integers between 0 and 100")
    table=json.loads((OUT/reader/"models.json").read_text())[arm]
    q=panel(dict(zip(LEAVES,scores,strict=True)),VARIANTS[arm][1])
    v=table["reference"]
    p=chance(table["score"],q)
    rank=50*(bisect_right(v,q)+bisect_left(v,q))/len(v)
    report=dict(reader=reader,arm=arm,components=dict(zip(LEAVES,scores)),q=q,
        weight_coverage=90 if arm=="new" else 86.25,
        training_range=[min(v),max(v)],reference_size=len(v),training_median=median(v),
        beyond_training_range=not min(v)<=q<=max(v),reference_percentile=rank,
        equal_prior_group_probability={"AB":p,"C":1-p},
        reference_points=100*p,
        meaning="两组等额时的期刊参照。保留内容原分。参照量不表示物理价值、正确性或投稿录用率。")
    if category:
        if category not in SAME: raise ValueError("This field has no same-tier three-venue test")
        report["three_venue_given_category"]=scope_probs(table["scope"],category,q)
        report["scope_note"]="另一个独立分母。只在指定的三家专业刊之间比较，各占三分之一先验。"
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("arm",choices=BATCHES)
    p.add_argument("values",nargs=7,type=int,help="S I2 I3 I4 V D P")
    p.add_argument("--reader",default="codex",choices=["codex","mlx"])
    p.add_argument("--scope",choices=tuple(SAME))
    a=p.parse_args()
    print(json.dumps(estimate(a.values,a.reader,a.arm,a.scope),ensure_ascii=False,indent=2,allow_nan=False))

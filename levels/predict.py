"""Compute published-sample relevance from a grade-first reading."""
import argparse
from bisect import bisect_left,bisect_right
import json
from levels.design import OUT,ARMS
from levels.lock import convert,VERSIONS
from paper_eval.score import LEAVES,panel
from paired.model import chance


def predict(arm,values,model_file=OUT/"models.json"):
    if arm not in ARMS:raise ValueError("Unknown score family")
    s=convert(arm,values)
    items=dict(zip(LEAVES,s,strict=True))
    q=panel(items,VERSIONS[arm])
    fitted=json.loads(model_file.read_text())[arm]
    ref=fitted["reference"]
    p=chance(fitted["score"],q)
    return dict(arm=arm,levels=values if arm=="level" else None,components=items,q=q,
                coverage=90 if arm=="new" else 86.25,
                reference_range=[min(ref),max(ref)],outside=not min(ref)<=q<=max(ref),
                percentile=50*(bisect_left(ref,q)+bisect_right(ref,q))/len(ref),
                probability_AB=p,probability_C=1-p,reference_points=100*p,
                meaning="2020 年同版校准，两组各半。期刊参照与学术质量分别报告，不能解释为投稿录用率。")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("arm",choices=ARMS)
    p.add_argument("values",type=int,nargs=7,help="S I2 I3 I4 V D P, level requires 0..6, other versions 0..100")
    a=p.parse_args()
    try:
        print(json.dumps(predict(a.arm,a.values),ensure_ascii=False,indent=2))
    except ValueError as exc:
        p.error(str(exc))

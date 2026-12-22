"""Interactive-free command line for review arithmetic and venue inference."""
import argparse
import json
from pathlib import Path

from .catalog import RESULTS, field
from .score import RULES, score, LEAVES, panel
from .model import adjusted, predict, pair_predict, class_prob, rank


def infer(model, cat, items, sample, pair=None):
    q=panel(items)
    if field(cat) is None:
        raise ValueError("请给出受支持的 arXiv 主分类")
    ll=model["ll"]["norm"]
    x=adjusted(q,field(cat),ll["offsets"])
    limits=ll["span"]
    pop=sample=="population"
    prior=predict(model,cat,population=pop,arm="field")
    p=predict(model,cat,q,population=pop)
    warnings=[]
    if not limits[0]<=x<=limits[1]:
        warnings.append("超出全体训练分数范围，概率是外推")
    f=ll["offsets"].get(field(cat))
    if not f or not f["usable"]:
        warnings.append("没有足够的共同参照刊，未作领域修正")
    if cat not in model["population" if pop else "panel"]["by_category"]:
        warnings.append("缺少该细分方向的训练数据，使用较宽方向或全局先验")
    top=rank({k:v for k,v in p.items() if k!="OTHER"})
    output=dict(reference=sample,category=cat,q=q,q_adj=x,coverage=90,
                top3={k:p[k] for k in top},other=p.get("OTHER",0.0),
                class_given_catalog=class_prob(p),domain_only=prior,all=p,
                warnings=warnings,
                meaning="首版节选与指定已发表样本的相似性，不能解释成录用率、正确率或完整学术质量。")
    if pair:
        if pair not in model["pairs"]:
            raise ValueError("可用的两刊组合为 "+", ".join(model["pairs"]))
        limits=model["pairs"][pair]["span"]
        output["equal_prior_pair"]=pair_predict(model,pair,x)
        if not limits[0]<=x<=limits[1]:
            warnings.append("超出指定两刊训练分数范围")
    return output


def main():
    p=argparse.ArgumentParser(prog="python -m paper_eval",description="物理与天文论文评分和期刊参照")
    s=p.add_subparsers(dest="command",required=True)
    a=s.add_parser("score",help="从一份 JSON 文件计算评分")
    a.add_argument("input",type=Path)
    b=s.add_parser("predict",help="按七项节选分数估计发表去向")
    b.add_argument("category",help="arXiv 主分类，例如 gr-qc")
    b.add_argument("scores",type=int,nargs=7,metavar="SCORE",help="依次为 S I2 I3 I4 V D P")
    b.add_argument("--sample",choices=["population","panel"],default="population")
    b.add_argument("--pair",help="另报已标定的两刊等先验结果，例如 PRL/PRD")
    args=p.parse_args()
    try:
        if args.command=="score":
            data=json.loads(args.input.read_text(encoding="utf8"))
            result={k:score(**v) for k,v in data.items()}
        else:
            model=json.loads((RESULTS/"fit.json").read_text())
            result=infer(model,args.category,dict(zip(LEAVES,args.scores)),args.sample,args.pair)
    except (OSError,TypeError,ValueError,KeyError) as e:
        p.error(str(e))
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))


if __name__=="__main__":
    main()

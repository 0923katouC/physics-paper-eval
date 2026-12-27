"""Offline command line. Each independent record is write-once."""
import argparse
import json
from pathlib import Path
import subprocess

from venue.use import forecast, packet, lock_review, lock_prediction, reveal, get_json
from venue.text import FIELDS, POOL


def main():
    p=argparse.ArgumentParser(prog="python -m venue",description="物理与天文论文匿名初读与期刊定位")
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("categories",help="列出主分类及其候选刊")
    a=sub.add_parser("predict",help="按七项匿名初评分试算，不写文件")
    a.add_argument("category")
    a.add_argument("values",type=int,nargs=7,metavar="SCORE",help="依次为 S I2 I3 I4 V D P")
    a.add_argument("--text",type=Path,help="匿名英文节选，UTF-8 纯文本")
    a.add_argument("--pair",help="在候选刊中取两刊，按设计比例条件化，如 PRL/PRD")
    a=sub.add_parser("packet",help="从英文首版 PDF 制作待人工复核的匿名材料")
    a.add_argument("pdf",type=Path)
    a.add_argument("metadata",type=Path,help="本地 JSON，含 year、title、names")
    a.add_argument("directory",type=Path)
    a=sub.add_parser("review",help="封存独立评阅的 JSON，核对片段号与页码")
    a.add_argument("directory",type=Path)
    a.add_argument("worksheet",type=Path)
    a=sub.add_parser("freeze",help="初评分封存后计算各模型概率并写入 prediction.json")
    a.add_argument("directory",type=Path)
    a.add_argument("category")
    a=sub.add_parser("reveal",help="各模型封存后对照真实刊名，保存整套预测的核对结果")
    a.add_argument("directory",type=Path)
    a.add_argument("journal",help="真实刊物代码，候选集以外填 OTHER")
    x=p.parse_args()
    try:
        if x.action=="predict":
            response=forecast(x.category,x.values,x.text.read_text(encoding="utf8") if x.text else "",
                              pair=x.pair.split("/") if x.pair is not None else None)
        elif x.action=="packet":
            response=packet(x.pdf,x.directory,get_json(x.metadata))
        elif x.action=="review":
            response=lock_review(x.directory,x.worksheet)
        elif x.action=="freeze":
            response=lock_prediction(x.directory,x.category)
        elif x.action=="reveal":
            response=reveal(x.directory,x.journal)
        else:
            response=[dict(category=c,field=field,candidates=POOL[c]) for c,field in FIELDS.items()]
    except (OSError,KeyError,ValueError,TypeError,subprocess.SubprocessError) as exc:
        p.error(str(exc))
    print(json.dumps(response,indent=2,ensure_ascii=False,allow_nan=False))


if __name__=="__main__":
    main()

"""Offline single-paper workflow from anonymous v1 evidence to a locked forecast."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from math import fsum
from pathlib import Path
import re
import secrets
import subprocess

from paired.evidence import pool, short
from paper_eval.catalog import CLASS, file_hash
from paper_eval.model import rank
from paper_eval.score import LEAVES
from venue import OUT, PROMPT
from venue.model import predict, components, raw
from venue.text import COEFFICIENTS, load, encode, tokenize, FIELDS

STRATEGIES=("v22","scores","combined","scope")
RISK=re.compile(r"(?i)\b(?:arxiv|doi|published\s+(?:in|by)|submitted\s+to|accepted\s+(?:in|by)|"
                r"jhep|jcap|mnras|apj|apjl|prl|prd|phys(?:ical)?\.?\s*rev(?:iew)?)\b|"
                r"10\.\d{4,9}/|https?://|@|\b\d{4}\.\d{5}(?:v\d+)?\b")
SCHEMA="physics-paper-eval/v2.3"
SCOPE="给定主分类与候选刊，A 或 B 和 C 各占一半，组内按试验设计抽样。只估计已发表论文去向。"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def save_new(path, value):
    with path.open("x",encoding="utf8") as stream:
        json.dump(value,stream,indent=2,ensure_ascii=False,allow_nan=False)
        stream.write("\n")


def get_json(path):
    return json.loads(path.read_text(encoding="utf8"))


def packet(pdf,directory,metadata):
    """Raw text is held in memory. Only the redacted card goes to the reading side."""
    if directory.exists():
        raise FileExistsError("请另选空白路径，保留已有记录")
    year=str(metadata["year"])
    if not re.fullmatch("[12][0-9]{3}",year):
        raise ValueError("year 须为首版年份")
    if not isinstance(metadata["title"],str) or not isinstance(metadata["names"],list):
        raise ValueError("须提供题名 title 与作者姓氏列表 names，用于遮蔽")
    if not metadata["title"].strip() or any(not isinstance(n,str) for n in metadata["names"]):
        raise ValueError("题名或姓氏字段格式不正确")
    data=subprocess.run(["pdftotext","-enc","UTF-8",str(pdf.resolve()),"-"],
                        stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=120)
    parts=short(*pool(data.stdout.decode("utf8"),metadata))
    pages=[p for p,s in parts]
    if len(parts)<4 or max(pages)<2:
        raise ValueError("缺少足够的英文正文。请补充去标识材料或弃评。")
    alias=secrets.token_hex(6)
    reader=directory/"reader"
    reader.mkdir(parents=True)
    card=dict(alias=alias,year=year,items=[s for p,s in parts])
    save_new(reader/"card.json",card)
    (reader/"rubric.txt").write_bytes(PROMPT.read_bytes())
    instruction=(Path(__file__).parent/"single.zh.txt").read_bytes()
    (reader/"guide.txt").write_bytes(instruction)
    save_new(directory/"source.json",dict(schema=SCHEMA,source=file_hash(pdf),pages=pages,alias=alias,
             original_card=digest(card),created=now(),rules=file_hash(PROMPT),guide=file_hash(reader/"guide.txt"),
             text_digests=[digest(s) for p,s in parts]))
    return dict(blind=alias,fragments=len(parts),reader=str(reader),
        message="先逐段人工检查匿名性和提取错误，只将 reader 目录给评阅者。保留片段数量和原顺序。")


def weights(need_text):
    hashes=get_json(OUT/"lock.json")
    for path in [OUT/"model.json",*([COEFFICIENTS] if need_text else [])]:
        if file_hash(path)!=hashes["results/venue/"+path.name]:
            raise ValueError("模型校验失败")
    return get_json(OUT/"model.json"),load() if need_text else None


def forecast(category,items,text="",*,model=None,lex=None,pair=None):
    if type(items) is not list or not all(type(x) is int for x in items):
        raise ValueError("匿名初读使用七个整数，依次为 S、I2、I3、I4、V、D、P")
    q=raw(items)[0]
    result=dict(schema=SCHEMA,category=category,items=dict(zip(LEAVES,items,strict=True)),
                q=q,weight_coverage=86.25,scope=SCOPE,warnings=[])
    alerts=result["warnings"]
    if category not in FIELDS:
        alerts.append("主分类超出 26 类验证范围，仅报告内容初评分。")
        return result
    if not isinstance(text,str):
        raise ValueError("请使用 UTF-8 英文匿名节选")
    text=text.strip()
    if RISK.search(text):
        alerts.append("材料疑含出处或身份信息。移除线索并复核后再用主题模型。")
        text=""
    if model is None:
        model,lex=weights(bool(text))
    f=FIELDS[category]
    signals=encode(Counter(tokenize(text)),category,lex) if text else None
    args=dict(category=category,items=items,signals=signals)
    out=predict(args,model)
    available=out["models"]["combined"]["used"]=="combined"
    if text and not available:
        alerts.append("匹配的主题词不足，仅显示评分模型。")
    if not text:
        alerts.append("未使用主题证据，组内按既定配额分配。")
    ref=model["norms"]["reference"]
    outside=not (min(ref)<=q<=max(ref))
    if outside:
        alerts.append("初评分超出校准样本范围，概率属于外推，应复核全文。")
    result.update(field=f,calibration_n=len(ref),field_n=model["norms"]["fields"][f]["n"],
                  range=[min(ref),max(ref)],outside=outside,has_text=available,
                  candidates=sorted(model["shares"][category]),methods={})
    if pair:
        if len(pair)!=2 or len(set(pair))!=2 or not set(pair)<=set(result["candidates"]):
            raise ValueError("两本期刊须互异，且同在本主分类的候选集中")
        result["pair_denominator"]="仅以所选两刊的概率和为分母，保留试验设计比例。"
    for k in STRATEGIES:
        if k in ("combined","scope") and not available:continue
        m=out["models"][k]
        p=m["p"]
        pr=m["prob"]
        order=rank(pr,len(pr))
        info=dict(p_AB=p,p_C=1-p,J=100*p,
            threshold="AB" if p>=.8 else "C" if p<=.2 else "review",
            candidates={j:pr[j] for j in order},first=order[0],
            log_odds_contributions=components(args,model,"v22" if k=="scope" else k))
        if pair:
            den=fsum(pr[j] for j in pair)
            info["conditional_pair"]={j:pr[j]/den for j in pair}
        result["methods"][k]=info
    return result


def worksheet(card,record):
    if set(card)!={"alias","year","items"} or not isinstance(card["items"],list):
        raise ValueError("匿名卡片格式不正确")
    if not all(isinstance(t,str) and t.strip() for t in card["items"]):
        raise ValueError("片段不可为空")
    expected={"alias","task","values","refs","flag","note"}
    if set(record)!=expected or record["alias"]!=card["alias"]:
        raise ValueError("评阅字段或匿名编号与材料不匹配")
    if record["task"] not in ("T","M","N","O","D","E","X") or record["flag"] not in ("-","R","L"):
        raise ValueError("任务或风险标记无效")
    refs=record["refs"]
    if not isinstance(refs,list) or any(type(i) is not int or not 1<=i<=len(card["items"]) for i in refs):
        raise ValueError("片段号须在给定材料范围内，从 1 开始")
    if not isinstance(record["note"],str) or len(record["note"].strip())<8:
        raise ValueError("请记录可回查的物理判断和条件，或说明弃评依据")
    if record["task"]=="X":
        if record["values"]!=[] or refs:
            raise ValueError("弃评时 values 和 refs 均应为 []")
    elif not refs or not isinstance(record["values"],list) or len(record["values"])!=7 or any(
        type(v) is not int or not 0<=v<=100 for v in record["values"]):
        raise ValueError("有分行须给七个 0 至 100 的整数和支持片段")


def lock_review(directory,source):
    record=get_json(source)
    card=get_json(directory/"reader/card.json")
    control=get_json(directory/"source.json")
    worksheet(card,record)
    if (control["alias"]!=card["alias"] or len(control["pages"])!=len(card["items"])
        or file_hash(directory/"reader/rubric.txt")!=control["rules"]
        or file_hash(directory/"reader/guide.txt")!=control["guide"]):
        raise ValueError("请核查匿名编号、片段数量、提示词与工作表版本")
    changed=[i for i,(t,s) in enumerate(zip(card["items"],control["text_digests"],strict=True),1)
             if digest(t)!=s]
    payload=dict(schema=SCHEMA,record=record,card=digest(card),control=digest(control),changed=changed,
                 pages=sorted({control["pages"][r-1] for r in record["refs"]}),created=now())
    save_new(directory/"review.json",payload)
    return dict(review_sha256=file_hash(directory/"review.json"),pages=payload["pages"],changed=changed)


def from_record(r,card,cat):
    if r["task"]=="X":
        result=dict(abstain=True,reason=r["note"])
    else:
        result=forecast(cat,r["values"]," ".join(card["items"]))
        if r["flag"]!="-":
            result["warnings"].append("评阅者报告了识别风险，请单独统计。")
    return result


def lock_prediction(directory,cat):
    review=get_json(directory/"review.json")
    card=get_json(directory/"reader/card.json")
    r=review["record"]
    if review["card"]!=digest(card) or review["control"]!=digest(get_json(directory/"source.json")):
        raise ValueError("材料在初评后发生变化")
    worksheet(card,r)
    result=from_record(r,card,cat)
    z=dict(schema=SCHEMA,blind=r["alias"],created=now(),review=digest(review),
           model=file_hash(OUT/"lock.json"),result=result)
    save_new(directory/"prediction.json",z)
    return dict(prediction_sha256=file_hash(directory/"prediction.json"),**result)


def reveal(directory,journal):
    p=get_json(directory/"prediction.json")
    review=get_json(directory/"review.json")
    card=get_json(directory/"reader/card.json")
    if (p["review"]!=digest(review) or review["card"]!=digest(card) or
        review["control"]!=digest(get_json(directory/"source.json")) or
        p["model"]!=file_hash(OUT/"lock.json")):
        raise ValueError("初评、匿名材料或校准版本已变动")
    z=p["result"]
    r=review["record"]
    expected=from_record(r,card,z.get("category"))
    if expected!=z:
        raise ValueError("初评计算结果与原预测不一致")
    inside=journal in z.get("candidates",())
    report={}
    if inside:
        for name,r in z["methods"].items():
            y=CLASS[journal]!="C"
            hit=(r["p_AB"]>=.5)==y
            report[name]=dict(group_hit=hit,top1=r["first"]==journal,
                    top3=journal in rank(r["candidates"]),assigned=r["candidates"][journal],
                    answered=r["threshold"]!="review")
    status=("abstained" if z.get("abstain") else "unsupported" if "methods" not in z
            else "in_scope" if inside else "outside_set")
    result=dict(prediction_sha256=file_hash(directory/"prediction.json"),journal=journal,
                status=status,comparison=report,created=now())
    save_new(directory/"outcome.json",result)
    return result

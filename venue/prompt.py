"""A compact equivalent of the two numeric predictors for a standalone Chinese prompt."""
from pathlib import Path
import argparse
import json
import math

from paired.model import chance
from paper_eval.catalog import CLASS, ROOT, rows
from paper_eval.score import RULES, LEAVES
from venue import PROMPT,OUT
from venue.model import normalize,raw
from venue.text import FIELDS,DESIGN,POOL
from venue.freeze import verify

DEST=ROOT/"prompts/physics-paper-eval-v2.3.txt"
CENTER=80.
SEC="## 十四 "
OPEN="""# 物理与天文论文评价 · v2.3 工作流版

直接附上论文并在“文献输入”中指定任务。默认按第一至十一节独立深评。需要期刊定位时，先用第十二节记录初评分和可复核依据。保存记录后，才执行第十三、十四节。若要检验盲评表现，应把评分与预测分给互相隔离的评阅者，评分端不接收真实出版信息。已经见过刊名时应主动标明。实验复算使用仓库中独立封存的原始版本。

本版保留 v2.2 第一至十三节的评分规则与 15 类物理问题核查标准，更新第十四节的条件概率计算。完整盲评实际用的是 v2.2。下述概率函数来自已经封存的分项与独立检验。本工作流的文字编排没有另行重测。"""


def compact(model):
    """Compose field moments, affine standardization and the linear v2.2 score."""
    one=model["fits"]["v22"]
    slope=one["coef"][0]/one["scale"][0]
    simple=(one["intercept"]+slope*(CENTER-one["center"][0]),slope)
    fit=model["fits"]["scores"]
    assert len(fit["coef"])==8
    weights=[RULES["v1"][k] for k in LEAVES]
    out={}
    for key,norm in model["norms"]["fields"].items():
        origin=normalize(raw([CENTER]*7),model["norms"],key)
        a=fit["intercept"]+math.fsum(t*(z-c)/s for t,z,c,s in
             zip(fit["coef"],origin,fit["center"],fit["scale"],strict=True))
        partial=[b/(s*t) for b,s,t in zip(fit["coef"],fit["scale"],norm["scale"],strict=True)]
        slopes=[v+partial[0]*w/sum(weights) for v,w in zip(partial[1:],weights,strict=True)]
        out[key]=(a,*slopes)
    return simple,out


def format_row(values):
    return " | ".join(f"{v:.12f}" if v else "0" for v in values)


def logistic(a):
    return 1/(1+math.exp(-a))


def verify_compact(m,vectors=None):
    base,fields=compact(m)
    def rounded(v):return list(map(float,format_row(v).split(" | ")))
    a,b=rounded(base)
    samples=[[80.]*7,[0.]*7,[100.]*7,*[[80+int(i==j) for j in range(7)] for i in range(7)]]
    delta=0.
    n=0
    for name,coef in fields.items():
        a2,*slope=rounded(coef)
        cases=[*samples,*(vectors.get(name,[]) if vectors is not None else [])]
        for values in cases:
            t=raw(values)
            z=normalize(t,m["norms"],name)
            p=logistic(a2+math.fsum((x-CENTER)*v for x,v in zip(values,slope,strict=True)))
            delta=max(delta,abs(p-chance(m["fits"]["scores"],z)),
                      abs(logistic(a+b*(t[0]-CENTER))-chance(m["fits"]["v22"],t[0])))
            n+=1
    assert delta<1.e-9,delta
    return n,delta


def build(model):
    base,fields=compact(model)
    f_list=list(dict.fromkeys(FIELDS.values()))
    indices={f:"F"+str(i).zfill(2) for i,f in enumerate(f_list,1)}
    ref=model["norms"]["reference"]
    one,two=base
    old=PROMPT.read_text(encoding="utf8").split(SEC)[0].rstrip()
    body=OPEN+"\n\n"+old.split("\n\n",2)[2]
    assert body[body.index("## 一 "):]==old[old.index("## 一 "):]
    sections=[body, f"""## 十四 已发表样本中的候选期刊定位

### 14.1 核查能否定量比较

本节的输入仅限第十二节七个原始整数、真实研究主分类和同一份匿名首版正文材料。先说明主要物理结果、比较对象、关键条件、所据页码及识别风险，保存初评分与未舍入的 q。不能把深评、二手简介或摘要评分代入。只要正文证据不足、七项有缺失或主分类超出下表，就保留能核实的内容并停止数值定位。若多个主分类都合理，在相应候选集分别计算，不能根据结果选分类。

以 2020 年 240 篇校准材料中可评的 {len(ref)} 篇为评分参照。等额设计下，组别 A 或 B 的先验概率为 0.5，专业研究刊等构成的 C 组同为 0.5。A 组为 Nature 和 Science。B 组为 PRL、PRX、NatPhys、NatAstron、ApJL、PRXQuantum、NatCommun、SciAdv。其余候选刊归 C 组。这里的分组描述预设的编辑定位。文中的可信度 C 是另一项独立判断。

先报原始 q。只有初评分已保存且可核对运算时才继续。超出 {min(ref):.2f} 至 {max(ref):.2f} 的校准范围时注明外推，优先复核正文。只凭七项，报告下列两种定位并说明差异。禁止将其中任何一项用于修改物理分项。

### 14.2 只用总分的基准与七项模型

将对数优势 L 换成两组概率，p = 1 / (1 + exp(−L))，P(A 或 B) = p，P(C 组) = 1 − p。另可报告期刊定位读数 J = 100p。J 的差异只度量对去向的判断。

总分基准按 L₀ = ({one:.12f}) + ({two:.12f}) × (q − 80) 计算。q 必须由原始分项和 86.25 的分母求得。本节所有模型都直接读原分，不能先做第 12.3 节的可选偏移修正。

分项校准按 L₁ = a + bS × (S − 80) + b2 × (I2 − 80) + b3 × (I3 − 80) + b4 × (I4 − 80) + bV × (V − 80) + bD × (D − 80) + bP × (P − 80) 计算。用下表中对应研究方向的一行。这里的 80 是展开点。系数已包含原始加权和、领域均值与尺度的部分校正及概率校准。它们与学术权重分开。系数小或为零不能推出该项在物理上不重要。"""]
    block=["方向 | 名称 | a | bS | b2 | b3 | b4 | bV | bD | bP","---|---|---:|---:|---:|---:|---:|---:|---:|---:"]
    for f in f_list:block.append(f"{indices[f]} | {f} | "+format_row(fields[f]))
    sections.append("\n".join(block))
    if all(not any(row[4:]) for row in fields.values()):
        sections.append("本次分项校准中，非负回归只给 S、I2 和 I3 分配了正系数。其余四项在本预测式中直接系数为零，仍按原权重进入 q。两个模型都须先完成全部七项评阅，不得按这些预测系数打分。")
    sections.append("""### 14.3 在主分类内分配刊名概率

先按真实主分类选择唯一对应行，再按该行的方向编号使用上面的系数。下表左右两列的括号表示相对抽样份额。只用评分时，两模型都按下式分配。左列某刊概率为 p 乘该刊份额除以左列份额之和。右列某刊概率为 (1−p) 乘该刊份额除以右列份额之和。例如 gr-qc 只有 PRL 在左列，右列 PRD 占一半，因此 PRL 与 PRD 的概率分别为 p 和 (1−p)/2。只在这两刊间比较时，再分别除以 p+(1−p)/2。此条件化保留原设计份额，不会把两刊变成等先验。

缺少候选外概率估计。若真实问题是开放投稿，请把结果写成有条件的方向参照，并说明未覆盖的方向。不要为了凑齐三个刊名向集合中添加新刊。""")
    block=["主分类 | 方向 | A 或 B | C 组","---|---|---|---"]
    for c,f in FIELDS.items():
        def side(g):
            return "、".join(j+"("+str(DESIGN[c,j])+")" for j in POOL[c] if (CLASS[j]!="C")==g)
        assert all(abs(model["shares"][c][j]-DESIGN[c,j]/sum(
            DESIGN[c,u] for u in POOL[c] if (CLASS[u]=="C")== (CLASS[j]=="C")))<1e-12 for j in POOL[c])
        block.append(f"{c} | {indices[f]} | {side(True)} | {side(False)}")
    sections.append("\n".join(block))
    g=logistic(fields[FIELDS["gr-qc"]][0])
    sections.append(f"试算校验。选择 gr-qc，七项均为 80 时，q 为 80，按总分基准得到 p = {logistic(one):.4f}，按分项校准得到 p = {g:.4f}。后者在五本候选刊中给 PRL {100*g:.2f}%、PRD {50*(1-g):.2f}%。若已知仅可能在这两刊发表，保留原份额后，PRL 占两刊概率和的 {100*g/(g+(1-g)/2):.2f}%。分母改变，物理分项未变。")
    sections.append("""### 14.4 何时加入英文主题

有同一份去标识英文节选且可访问冻结模型时，可在项目中的 venue-calculator.html 使用“领域、七项与主题”，或运行 python -m venue predict 主分类 S I2 I3 I4 V D P --text anonymous.txt。还可用“只调整组内刊名”保持总分基准的分组概率，单独比较读者方向。词表来自独立历史摘要。禁止在没有实际运行模型的情况下估算关键词效应、替代模型系数或编造联合概率。若只有本文件，按第 14.2 和 14.3 节复算两种分数模型即可。

### 14.5 输出和复查

用一张表列出版本、主分类、模型、q、p、1−p、首选及候选刊完整概率。检查两组之和及各刊概率总和均为 1。若任何模型没有足够输入，写明缺项。分组比较以 0.5 为界。选择性判断只在 p ≥ 0.8 或 p ≤ 0.2 时给方向性意见，其余标记待复核。揭晓时保留弃评和候选外记录，报告作答数、覆盖率、判断错误和相应概率。不能根据揭晓后的刊名更换评分或阈值。

这些概率来自有 DOI、进入指定候选刊的历史样本。实际投稿去向、是否接受、文章的物理正确性和持续价值需要各自的证据。最后按第 13.3 节核查哪些判断真实改变，哪些后续使用独立于原研究。""")
    return "\n\n".join(sections)+"\n"


def main(dest):
    verify()
    m=json.loads((OUT/"model.json").read_text())
    data={f:[] for f in set(FIELDS.values())}
    for r in rows(OUT/"papers.csv"):
        if r["q"]:data[r["field"]].append([int(r[k]) for k in LEAVES])
    n,diff=verify_compact(m,data)
    s=build(m)
    dest.write_text(s,encoding="utf8")
    print("Direct coefficients reproduced on",n,"examples. Maximum probability error",diff)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dest",type=Path,default=DEST)
    main(p.parse_args().dest)

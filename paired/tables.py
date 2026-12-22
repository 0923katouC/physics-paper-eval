"""Generate the human-readable tables directly from audited aggregates."""
from paired.draw import ROOT,OUT,BATCHES,engines
from paired.journals import FOCUS
from paired.report import Tables,FIELDS,n,pct,ci,hit
from levels.design import ARMS,OUT as LEVELS
from paper_eval.catalog import CLASS

NAME=dict(old="原版",new="v2.1",anchor="证据分档",level="成果分级",topic="仅主题")
SET={"codex":"2023 年首评","repeat":"2023 年独立重评","level_test":"2022 年补充检验"}


def table(head,items):
    output=["","| "+" | ".join(head)+" |","|---"+"|---:"*(len(head)-1)+"|"]
    for row in items:
        assert len(row)==len(head)
        output.append("| "+" | ".join(str(u) for u in row)+" |")
    return [*output,""]


def value(t,k,d=3):
    return n(t[k],d)+"（"+ci(t,k,d)+"）"


def write_report(target,main=OUT,levels=LEVELS):
    cases=list(engines())+(["level_test"] if (levels/"metrics.csv").exists() else [])
    datasets={r:Tables(levels if r=="level_test" else main) for r in cases}
    def armkeys(who):return ARMS if who=="level_test" else BATCHES
    def find(who,book,**cond):
        if who!="level_test":cond["reader"]=who
        return datasets[who].one(book,**cond)
    def metric(who,arm,part="common",field="全部"):
        return find(who,"metrics",sample=part,arm=arm,field=field)
    def score(who,arm,field):
        return metric(who,arm,"field",field)
    doc=["# 同篇盲测的分领域、分期刊统计","",
          "表中 2023 年两轮使用同一批论文，材料不变，评阅上下文与顺序更新。2022 年的 480 篇检验文章未进入前两轮。各次校准都使用同一批 2020 年主组材料，每次重新读文给分。年份根据 arXiv 首版编号确定。","",
          "A 或 B 对 C 为预先规定的两类发表定位。两侧在每个主分类内等额抽取。AUC 表示排序能力，平分计半。主表先按主分类计算，再按原计划篇数加权。对数损失越低越好。括号为 95% 区间，区间条件于当前评阅和当前校准集。","",
          "[研究设计](paired-protocol.zh.md) · [统计方法](paired-principles.zh.md) · [成果分级的额外检验](levels-protocol.zh.md) · [全部原始表](../results/paired)","",
          "## 共同可评分样本","",
          "同一分母中比较三个版本。各轮的可评分篇数和设计不同，不跨轮相减。2023 年的第三版允许自由选取百分制分数。2022 年的第三版先按物理证据定级，每级对应一个固定分值。"]
    doc+=table(["评阅","版本","两组命中","准确率","同分类 AUC","两组中位数差","标准化均值差","对数损失"],
          [(SET[who],NAME[arm],hit(r),pct(r["accuracy"]),value(r,"within_auc"),n(r["gap"]),n(r["standardized_gap"]),n(r["loss"],4))
           for who in cases for arm in armkeys(who) for r in [metric(who,arm)]])
    doc+=["## 同篇差值","","每个候选版本减同轮原版。正的分差变化表示两组中位数相距更远。正的 AUC 变化表示错序减少。负的对数损失变化表示概率改善。此表只要求相应两版有分。"]
    doc+=table(["样本","比较版本","篇数","中位数差变化","同分类 AUC 变化","对数损失变化","改对 / 改错"],
          [(SET[who],NAME[arm],r["n"],value(r,"gap",2),value(r,"within_auc"),value(r,"loss",4),r["gains"]+" / "+r["losses"])
           for who in cases for arm in armkeys(who)[1:]
           for r in [find(who,"contrasts",sample="old_"+arm,arm=arm,reference="old",field="全部")]])
    doc+=["## 分数集中程度","","宽度取第 90 与第 10 百分位之差。最密计数对所有左闭右开、宽度为 10 分的区间取最大值。按刊名统计时每刊只贡献一个中位数。"]
    doc+=table(["样本","版本","论文宽度","最密论文数","最密占比","刊中位数宽度","最密期刊数","最密占比"],
          [(SET[who],NAME[arm],n(x["width80"]),x["count"]+"/"+x["n"],pct(x["fraction"]),
            n(y["width80"]),y["count"]+"/"+y["n"],pct(y["fraction"]))
           for who in cases for arm in armkeys(who)
           for x,y in [(find(who,"concentration",arm=arm,unit="papers"),
                        find(who,"concentration",arm=arm,unit="journals"))]])
    doc+=["## 分领域效果","","同一行内每个版本的分母相同。三版任一缺项的文章不进入这一行。各领域有多重比较和小样本问题，主要用来定位误差。"]
    for who in cases:
        arms=armkeys(who)
        doc+=["### "+SET[who],""]
        doc+=table(["领域","篇数",*(NAME[arm]+"命中" for arm in arms),*(NAME[arm]+" AUC" for arm in arms)],
             [(field,g[0]["n"],*(r["correct"] for r in g),*(value(r,"within_auc") for r in g))
              for field in FIELDS for g in [[score(who,arm,field) for arm in arms]]])
        doc+=table(["领域",*(NAME[a]+"分差" for a in arms),*(NAME[a]+"损失" for a in arms)],
             [(field,*(n(r["gap"],2) for r in g),*(n(r["loss"],4) for r in g))
              for field in FIELDS for g in [[score(who,arm,field) for arm in arms]]])
    doc+=["## 逐刊分布","","每格为中位数以及括号内第 25 至 75 百分位。顺序按预设分组和期刊代码。同一刊内跨研究方向可能重叠。个别期刊只有数篇，不能据此给刊物排名。"]
    for who in cases:
        arms=armkeys(who)
        data=datasets[who].all("distribution",by="journal")
        t={(r["arm"],r["group"]):r for r in data if who=="level_test" or r["reader"]==who}
        names=sorted({j for a,j in t},key=lambda j:(CLASS[j],j))
        fmt=lambda r:n(r["median"],1)+"（"+n(r["q25"],1)+"–"+n(r["q75"],1)+"）"
        doc+=["### "+SET[who],""]
        doc+=table(["期刊","组别","篇数",*(NAME[arm] for arm in arms)],
                   [(j,CLASS[j],t["old",j]["n"],*(fmt(t[a,j]) for a in arms)) for j in names])
    doc+=["## 同方向的具体刊物对","","仅在两刊均有文章的主分类内配对。AUC 以第一本刊得分更高为正方向，按可比较的论文对数加权。每篇论文会出现在多对中。样本量按论文列出，区间按文章重抽。不同于在自然频数样本中预测具体刊名。"]
    for who in cases:
        arms=armkeys(who)
        lines=[]
        for j,k in FOCUS:
            sub=datasets[who].all("journal_pairs",reader=who,pair=j+"/"+k)
            if not sub:continue
            v={r["arm"]:r for r in sub}
            lines.append((j+" / "+k,sub[0]["n_first"]+" / "+sub[0]["n_second"],
                          *(value(v[a],"auc") for a in arms)))
        doc+=["### "+SET[who],""]
        doc+=table(["刊物对","篇数",*(NAME[a]+" AUC" for a in arms)],lines)
    doc+=["## 同层专业刊","","这里的文章另行等额抽取，并未进入以上主组。每个主分类均为三选一。按分数预测和只看主题的首选命中分别报告。等可能基线为 1/3。"]
    for who in engines():
        doc+=["### "+SET[who],""]
        doc+=table(["主分类","原版","v2.1","证据分档","仅主题"],
            [(k,*(hit(find(who,"scope",group=c,arm=a)) for a in (*BATCHES,"topic")))
             for c,k in (("gr-qc","gr-qc"),("hep-ph","hep-ph"),("hep-th","hep-th"),
                         ("astro-ph.CO","astro-ph.CO"),("astro-ph.GA","astro-ph.GA"),("astro-ph.HE","astro-ph.HE"),
                         ("物理三刊","物理三刊"),("天文三刊","天文三刊"),("all","总计"))])
    doc+=["## 覆盖与敏感性","","所有样本包括弃评行。弃评按两侧等概率处理，0.5 时归入 A 或 B。严格子集仅保留首版早于上线和已知发表日期、无已知身份风险、首页无出版标志且登记一致的文章。严格筛选改变了期刊比例，不能直接将其准确率与原配额组等同。"]
    doc+=table(["评阅","版本","含弃评","共同可评","无识别风险","严格筛选","移除 A 组"],
              [(SET[who],NAME[a],*(hit(metric(who,a,k)) for k in ("all","common","unflagged","early","only_B_C")))
               for who in cases for a in armkeys(who)])
    doc+=["[逐篇初评](../results/paired/codex_papers.csv) · [独立重评](../results/paired/repeat_papers.csv) · [分级检验](../results/levels/papers.csv) · [复算说明](paired-reproduce.zh.md)",""]
    target.write_text("\n".join(doc),encoding="utf8")


if __name__=="__main__":
    write_report(ROOT/"docs/paired-tables.zh.md")

"""Generate the full Chinese statistical appendix from the released tables."""
from paper_eval.catalog import ROOT, rows
from paired.figures import FIELDS
from venue import OUT
from venue.pairs import TARGETS
from venue.freeze import verify

NAME={"prior":"固定配额","v22":"v2.2 总分","old":"原版","new":"v2.1","level":"固定等级",
      "raw7":"原始七项","field":"只校正总分","scores":"分项校准","topic":"只用主题",
      "scope":"只调整组内","combined":"联合模型","ensemble":"四版合并"}
MAIN=["prior","v22","raw7","field","scores","topic","scope","combined"]


def pct(x):
    return f"{100*float(x):.1f}%" if x!="" else "—"


def num(x,d=3):
    return f"{float(x):.{d}f}".replace("-","−") if x!="" else "—"


def change(x,d=3,scale=1):
    return f"{scale*float(x):+.{d}f}".replace("-","−") if x!="" else "—"


def band(r,k,d=3,scale=1):
    return "["+", ".join(num(scale*float(r[k+v]),d) for v in ("_lo","_hi"))+"]"


def show(r,k,d=3):
    return num(r[k],d)+" "+band(r,k,d)


def ratio(r,k):
    return r[k]+"/"+r["n"]


def table(cols,lines,left=1):
    text=["| "+" | ".join(map(str,row))+" |" for row in
          (cols,["---"]*left+["---:"]*(len(cols)-left),*lines)]
    return "\n".join(text)


def build():
    verify()
    def load(name):return list(rows(OUT/(name+".csv")))
    metrics={(r["sample"],r["field"],r["method"]):r for r in load("metrics")}
    contrasts={(r["sample"],r["field"],r["method"],r["reference"]):r for r in load("contrasts")}
    def m(arm,subset="rated",field="全部"):return metrics[subset,field,arm]
    def d(arm,base="v22",subset="rated",field="全部"):return contrasts[subset,field,arm,base]
    parts=["# 完整 v2.2 的留出检验明细",
        "以下各表从[逐篇预测](../results/venue/predictions.json)、[真实标签](../data/levels/outcomes.csv)和[已核对指标](../results/venue/metrics.csv)生成。所有差值按同一篇论文配对。除注明 Wilson 区间外，方括号为固定评阅、校准和分组配额后重抽 5,000 次的 95% 区间。",
        "## 1　同一批有分文章上的模型比较",
        "用 v2.2 评分的同一批文章比较。A 或 B 组的预测概率至少为 0.5 时判为该组。AUC 按主分类内跨组文章对计算，再按原定篇数加权。灵敏度为 A 或 B 中判对的比例，特异度为 C 中判对的比例。"]
    parts.append(table(["模型","分组命中","命中率","灵敏度","特异度","同分类 AUC","分组损失","Brier"],
        [(NAME[a],ratio(m(a),"correct"),pct(m(a)["accuracy"]),pct(m(a)["sensitivity"]),
          pct(m(a)["specificity"]),num(m(a)["within_auc"]),num(m(a)["loss"],4),num(m(a)["brier"],4)) for a in MAIN]))
    parts.append("刊名损失等于分组损失加真实组内的刊名损失。给定主分类只剩一本候选刊的组，其组内损失为 0。候选数少于三本时，前三必然包含真实刊物。")
    parts.append(table(["模型","首选命中","首选命中率","前三命中","刊名损失","其中组内","多分类 Brier"],
        [(NAME[a],ratio(m(a),"first"),pct(m(a)["top1"]),ratio(m(a),"three"),num(m(a)["venue_loss"],4),
          num(m(a)["within_side_loss"],4),num(m(a)["venue_brier"],4)) for a in MAIN]))
    parts+=["## 2　配对差异和错误转换",
        "各行均减去 v2.2 总分基准。概率损失差越小越好，命中率差和排序差越大越好。只有联合模型的分组损失与同分类 AUC 容忍度组合是主判据。"]
    keys=[("accuracy","两组命中率"),("loss","分组对数损失"),("brier","分组 Brier"),("within_auc","同分类 AUC"),
          ("top1","首选刊命中率"),("top3","前三刊命中率"),("venue_loss","刊名对数损失"),("within_side_loss","真实组内损失")]
    base=m("v22");joint=m("combined");x=d("combined")
    parts.append(table(["指标","v2.2 总分","联合模型","联合减基准","配对区间"],
        [(t,num(base[k],4),num(joint[k],4),change(x[k],4),band(x,k,4)) for k,t in keys]))
    parts.append(table(["模型","分组改对","分组改错","首选改对","首选改错","分组损失差","刊名损失差"],
        [(NAME[a],*[d(a)[k] for k in ("group_gained","group_lost","venue_gained","venue_lost")],
          change(d(a)["loss"],4),change(d(a)["venue_loss"],4)) for a in MAIN if a!="v22"]))
    parts+=["## 3　各方向的分组与刊名",
        "每个方向原有 40 篇。表中分母为完整 v2.2 可评数。列中三个方法依次为总分基准、校正后的分项、联合模型。方向之间的候选数和期刊组成不同。"]
    def field(arm,f):return m(arm,"field",f)
    parts.append(table(["方向","篇数","总分分组","分项分组","联合分组","总分首选","分项首选","联合首选","联合 AUC"],
        [(f,field("v22",f)["n"],*[field(a,f)[k] for k in ("correct","first") for a in ("v22","scores","combined")],
          num(field("combined",f)["within_auc"])) for f in FIELDS]))
    parts.append("各方向的联合模型减基准。命中变化列以百分点计。领域样本少，区间未作多重比较修正。")
    parts.append(table(["方向","分组命中变化","95% 区间","分组损失差","95% 区间","首选命中变化","95% 区间"],
        [(f,change(r["accuracy"],1,100),band(r,"accuracy",1,100),change(r["loss"],3),band(r,"loss",3),
          change(r["top1"],1,100),band(r,"top1",1,100)) for f in FIELDS
         for r in [d("combined",subset="field",field=f)]]))
    parts+=["## 4　初评分与期刊定位读数",
        "初评 q 由物理判断计算。定位读数 J 等于联合模型对 A 或 B 的预测概率乘以 100。表中分差取 A 或 B 减 C 的中位数差，最密占比取半开 10 分区间能容纳的最大比例。"]
    spreads={(r["field"],r["measure"]):r for r in load("separation")}
    parts.append(table(["方向","篇数","q 分差及区间","q 最密占比","J 分差及区间","J 最密占比"],
        [(f,spreads[f,"q"]["n"],show(spreads[f,"q"],"gap",2),pct(spreads[f,"q"]["dense_share"]),
          show(spreads[f,"J"],"gap",1),pct(spreads[f,"J"]["dense_share"])) for f in ["全部",*FIELDS]]))
    parts+=["## 5　34 刊的真实样本分布",
        "按组别和期刊代码排列。中位数后为四分位范围，描述不同文章的分布。样本仅两三篇的期刊尤其不宜据此排序。命中数仅列联合模型。"]
    def quantile(r,k):
        return num(r[k+"_median"],1)+" ["+num(r[k+"_p25"],1)+", "+num(r[k+"_p75"],1)+"]"
    parts.append(table(["期刊","组","篇数","q 中位数与四分位","J 中位数与四分位","分组命中","首选命中"],
        [(r["journal"],r["position"],r["n"],quantile(r,"q"),quantile(r,"J"),r["combined_group_hits"],
          r["combined_first_hits"]) for r in sorted(load("journals"),key=lambda r:(r["position"],r["journal"]))],2))
    parts+=["## 6　26 个主分类的候选集","候选集在评阅之前固定。三列给出逐篇首选刊名命中数。"]
    parts.append(table(["主分类","候选刊","篇数","固定配额","总分基准","联合模型"],
        [(r["category"],r["candidates"].replace("|","、"),r["n"],r["prior_first_hits"],
          r["v22_first_hits"],r["combined_first_hits"]) for r in load("categories")],2))
    parts+=["## 7　两刊间的条件预测",
        "限实际发表于两刊之一，且同一主分类两刊均有样本的文章。按原概率和归一，保留配额。不同组合共用文章。每一行是单独的诊断，不作独立试验次数相加。[全部组合](../results/venue/conditional_pairs.csv)"]
    pairs={(r["pair"],r["method"]):r for r in load("conditional_pairs")}
    change_rows={r["pair"]:r for r in load("conditional_changes")}
    out=[]
    for j,k in TARGETS:
        name=j+"/"+k
        if name not in change_rows:continue
        r=change_rows[name]
        out.append([name,r["first_n"]+" / "+r["second_n"],
             *[ratio(pairs[name,a],"correct") for a in ("prior","v22","combined")],
             change(r["accuracy"],1,100),band(r,"accuracy",1,100)])
    parts.append(table(["两刊","篇数","固定配额","总分基准","联合模型","净增百分点","95% 区间"],out))
    parts+=["## 8　选择性判断与可靠性",
        "置信度取两组概率中较高者。覆盖率按达到门槛的篇数除以全部可评论文数计算，命中率只在作答文章中计算。此表使用 Wilson 区间。"]
    parts.append(table(["模型","门槛","作答数","覆盖率","命中数","命中率","95% 区间"],
        [(NAME[r["method"]],pct(r["threshold"]),r["answered"],pct(r["coverage"]),r["correct"],pct(r["precision"]),
          pct(r["lo"])+" 至 "+pct(r["hi"])) for r in load("selective") if r["method"] in ("v22","combined")]))
    parts.append("按预测为 A 或 B 的概率每 0.1 分箱，末箱包含 1。空箱保留。")
    parts.append(table(["联合模型概率段","篇数","平均预测","实际 A 或 B","实际比例","Wilson 95% 区间"],
        [(r["lower"]+" 至 "+r["upper"],r["n"],pct(r["p_mean"]),r["n_AB"],pct(r["observed"]),
          pct(r["observed_lo"])+" 至 "+pct(r["observed_hi"])) for r in load("calibration") if r["method"]=="combined"]))
    parts+=["## 9　四版共同可评与敏感性",
        "原版、v2.1、固定等级、v2.2 各自重新初读。四版合并同时需要四份评分，其余预测使用一次相应版本的初读。"]
    parts.append(table(["版本","分组命中","AUC","分组损失","首选命中","刊名损失"],
        [(NAME[a],ratio(r,"correct"),num(r["within_auc"]),num(r["loss"],4),ratio(r,"first"),num(r["venue_loss"],4))
        for a in ("old","new","level","v22","combined","ensemble") for r in [m(a,"common")]]))
    parts.append("严格筛选要求登记吻合、首版早于已知出版时间、首页无出版线索且 v2.2 未标记识别风险。全部组保留弃评并回退到设计先验。四版共同可评按同一批文章比较。")
    parts.append(table(["集合","基准分组","联合分组","基准首选","联合首选","分组损失差及区间"],
        [(label,ratio(m("v22",s),"correct"),ratio(m("combined",s),"correct"),
          ratio(m("v22",s),"first"),ratio(m("combined",s),"first"),show(d("combined",subset=s),"loss",4))
         for s,label in [("all","全部"),("rated","可评"),("common","四版共同"),("strict","严格筛选")]]))
    parts.append("[重启前后分布](../results/venue/restart.csv) · [全部配对差值](../results/venue/contrasts.csv) · [预设方案](venue-protocol.zh.md) · [口径与复算](venue-reproduce.zh.md)")
    p=ROOT/"docs/venue-tables.zh.md"
    p.write_text("\n\n".join(parts)+"\n",encoding="utf8")


if __name__=="__main__":build()

"""Study summary and independent single-reading experiment pages for the PDF."""
from html import escape

from paper_eval.catalog import ROOT,rows
from scripts.print_report import REPO,table
from venue import OUT


def image(name):
    svg=(ROOT/"docs/figures"/("venue-"+name+".svg")).read_text(encoding="utf8")
    return '<div class="art">'+svg[svg.index("<svg"):]+'</div>'


def available(demo):
    return not demo and (OUT/"criteria.json").exists()


def begin(add,notes,demo):
    if not available(demo):return
    from paired.report import Tables,n,hit
    trial=Tables(OUT)
    def m(k):return trial.one("metrics",sample="rated",method=k)
    a=m("v22")
    gap=trial.one("separation",field="全部",measure="q")
    J=trial.one("separation",field="全部",measure="J")
    common=list(rows(ROOT/"results/levels/papers.csv"))
    ids={r["blind"] for r in common if r["split"]=="holdout" and r["level_q"]}
    used=[r for r in rows(OUT/"papers.csv") if r["q"] and r["blind"] in ids]
    def line(k,label):
        x=m(k)
        return [label,hit(x),n(x["within_auc"],3),n(x["loss"],4),x["first"]+"/"+x["n"],n(x["venue_loss"],4)]
    verdict=escape(notes["system_lead"])
    add("研究结论　 /　 v2.3","物理与天文论文评价",verdict,
        """<p>对一篇论文先独立记录七项物理判断，再用同一份记录预测期刊。主分类限定候选刊。A 或 B 组包括 Nature、Science、PRL、ApJL 等，C 组包括 PRD、JHEP、JCAP、ApJ 等。每个主分类两侧各半。</p>
        <h2>完整 v2.2 的独立检验</h2>"""+
        table(["模型","分组命中","分类内 AUC","分组损失","首选刊命中","刊名损失"],
            [line("prior","只用配额"),line("v22","总分基准"),line("scores","分项校准"),line("combined","联合模型")],"dense")+
        f"""<p class="small">2020 年校准 238/240 篇，2022 年检验 {a["n"]}/480 篇。AUC 为同一主分类内跨组正确排序的比例，平分算半。两类损失按负对数概率平均，越小越好。</p>
        <h2>分差与论文价值如何区分</h2>"""+image("separation")+
        f"""<p class="small">图中八刊取自两版均有分的 {len(used)} 篇，点为中位数，线为四分位区间。左为 v2.2 内容分，中为逐项先判成果等级后的分数，右为联合模型的定位读数 J。</p>
        <p>在 v2.2 可评样本上，A 或 B 组减 C 组的原分中位数差为 {n(gap["gap"])} 分。J 是两组等先验时 A 或 B 的预测概率乘以 100，中位数差为 {n(J["gap"])}。J 的间距不能解释成知识增量的差值。</p>
        <p class="accent">前半部分报告 2023 年的两轮原版对照，后半部分报告 2022 年的独立样本与误判。读者可从<a href="{REPO}/blob/main/docs/workflow.zh.md">单篇使用说明</a>进入离线工具，核对每条评语和证据。</p>""")


def extra(add,notes,demo):
    if not available(demo):return
    from paired.report import Tables,n,pct,hit,ci
    t=Tables(OUT)
    labels={"v22":"v2.2 总分","prior":"只用配额","raw7":"原始七项","field":"只校正总分",
            "scores":"领域与七项","topic":"只用主题","scope":"只调整组内","combined":"联合模型",
            "ensemble":"四版合并","old":"原版","new":"v2.1","level":"分级版"}
    def m(k,s="rated"):return t.one("metrics",sample=s,method=k)
    def delta(name,ref="v22"):return t.one("contrasts",sample="rated",method=name,reference=ref)
    d=delta("combined")
    text=lambda k:escape(notes[k])
    def line(k):
        x=m(k)
        return [labels[k],hit(x),n(x["loss"],4),n(x["brier"],4),n(x["within_auc"],3),
                x["first"]+"/"+x["n"],n(x["venue_loss"],4)]
    rows1=[line(k) for k in ("prior","v22","raw7","field","scores","topic","scope","combined")]
    add("2022 年独立检验　 /　 单次评阅","一次初读的预测误差来自哪里",
        "评阅人只读完整 v2.2 和去标识证据。评分封存后，同一份内容记录分别进入各模型。12 个方向覆盖 26 个主分类，合计 34 刊。",
        """<p>原来的七项加权不变。校准时把各方向的一、二阶矩向整体收缩，补入相当于 20 篇的总体参照。另用 2019 和 2021 年共 46,998 篇历史摘要建立词表。从待测论文只读取初评时的首版匿名节选。</p>"""+
        table(["输入或调整","分组命中","损失","Brier","AUC","首选命中","刊名损失"],rows1,"dense")+
        f"""<p class="small">分组损失和刊名损失均为平均自然对数损失。Brier 为两组预测概率与 0 或 1 标签的均方误差。所有模型按同一批完整 v2.2 有分论文计算。AUC 先按主分类计算再按原定篇数加权。</p>
        <h2>主要检验 · 联合模型减总分基准</h2>"""+
        table(["量","差值","配对 95% 区间"],[(label,n(d[k],4,True),ci(d,k,4)) for k,label in
            [("loss","分组损失"),("within_auc","同分类 AUC"),("accuracy","分组命中率"),
             ("venue_loss","刊名损失"),("top1","首选刊命中率")]],"dense")+
        f"""<p>分组改对 {d["group_gained"]} 篇，改错 {d["group_lost"]} 篇。首选刊改对 {d["venue_gained"]} 篇，改错 {d["venue_lost"]} 篇。比率差以 1 为整体，0.01 相当于 1 个百分点。</p>
        <p>预设主判据要求分组损失差上限低于 0，且同分类 AUC 差下限高于 −0.03。只有该下限也高于 0 时，才认为排序得到改善。</p>
        <p class="accent">{text("system_effect")}</p>""")
    strict=m("combined","strict")
    add("2022 年独立检验　 /　 外推与复核","同一组输入在不同领域的表现",
        "蓝色为总分基准，紫色为联合模型。左侧判断两组去向，右侧从该主分类的候选刊中猜首选。横线为按主分类与定位组重抽的 95% 区间。",
        image("fields")+
        f"""<p>{text("system_fields")}</p>
        <p>对首版早于可核对的出版时间、首页未检出出版标记、登记吻合且评阅者没有报告识别风险的论文，联合模型分组判对 {hit(strict)}，总分基准判对 {hit(m("v22","strict"))}。筛选会改变期刊比例。</p>
        <p class="accent">各方向的候选数量和组成不同。区间反映这一批论文的抽样波动，未计入更换模型、重新抽取校准集或换人评阅的不确定性。局部结果仅供诊断。</p>""")
    sel=t.all("selective",method="combined")
    rows2=[(pct(z["threshold"]),z["answered"]+"/"+z["n"],pct(z["coverage"]),
             z["correct"]+"/"+z["answered"] if int(z["answered"]) else "—",
             pct(z["precision"]) if z["precision"] else "—",
             pct(z["lo"])+" 至 "+pct(z["hi"]) if z["lo"] else "—") for z in sel]
    add("2022 年独立检验　 /　 概率与覆盖率","哪些判断应留给进一步复核",
        "把模型给两组中较高的概率记为置信度。提高作答门槛会改变剩余的论文集合。判断准确程度与实际覆盖需要同时报告。",
        image("reliability")+
        """<p class="small">左图将 A 或 B 的概率按 0.1 分箱。横轴是各非空箱平均预测概率，纵轴是实际比例，斜线表示两者相等。右图为不同置信度门槛下的作答占比与命中率。竖线为 Wilson 95% 区间。</p>
        <h2>联合模型的判断阈值</h2>"""+
        table(["门槛","作答 / 可评","覆盖率","判对 / 作答","命中率","95% 区间"],rows2,"dense")+
        f"""<p>{text("system_threshold")}</p>
        <p class="accent">首版正文证据不足时应弃评。已有充分材料却无法有把握地区分期刊时，保留物理分项与概率，标为待复核。两种情形应分别计数。</p>""")
    pair_ids=["PRL/PRD","PRL/JHEP","PRL/JCAP","PRD/JHEP","PRD/JCAP","JHEP/JCAP",
              "ApJL/ApJ","ApJL/MNRAS","ApJ/A&A","ApJ/MNRAS","A&A/MNRAS"]
    pair_table=[]
    for ident in pair_ids:
        v={z["method"]:z for z in t.all("conditional_pairs",pair=ident)}
        if not v:continue
        base=v["v22"]
        pair_table.append([ident,base["first_n"]+" / "+base["second_n"],
                    hit(v["prior"]),hit(base),hit(v["combined"]),n(v["combined"]["loss"],3)])
    cm=[m(k,"common") for k in ("old","new","level","v22","combined","ensemble")]
    items=[[labels[z["method"]],hit(z),n(z["within_auc"],3),n(z["loss"],4),z["first"]+"/"+z["n"]] for z in cm]
    add("2022 年独立检验　 /　 候选刊","只在两刊间比较会怎样",
        "同一主分类中两刊均有可评样本时，取发表于两刊之一的论文。每篇将两刊的原概率除以它们的概率和，保留试验设计中的相对份额。",
        table(["限定两刊","两刊篇数","只用配额","总分基准","联合模型","联合损失"],pair_table,"dense")+
        f"""<p class="small">同一篇可出现在多行。小样本、配额不平衡和候选集合都会影响结果。两刊条件命中与原任务的多刊首选命中有不同分母。</p>
        <h2>四版都有分的同一批文章</h2>"""+
        table(["模型","分组命中","同分类 AUC","分组损失","首选刊命中"],items,"dense")+
        f"""<p>{text("system_pair")}</p>
        <p class="small"><a href="{REPO}/blob/main/docs/venue-protocol.zh.md">预设方案</a>　<a href="{REPO}/blob/main/docs/venue-model.zh.md">概率模型</a>　<a href="{REPO}/blob/main/results/venue/papers.csv">逐篇记录</a>　<a href="{REPO}/blob/main/docs/venue-reproduce.zh.md">重放与校验</a></p>""")

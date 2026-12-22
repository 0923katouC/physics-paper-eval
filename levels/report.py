"""Additional pages for the independently labelled 2022 sample."""
from html import escape
from scripts.print_report import table,REPO
from levels.design import ARMS,OUT


def extra(add,t,notes,demo):
    from paired.report import Tables, NAMES, FIELDS, pct, ci, hit, n
    def note(k):return escape(notes.get(k,"排版预检，数据由测试程序构造。"))
    if (t.source/"transfer.csv").exists():
        order=["initial","reuse","aligned","refit","average"]
        info={"initial":"首评自身","reuse":"复测沿用首评曲线","aligned":"复测先对齐尺度",
              "refit":"复测自行校准","average":"两次概率平均"}
        rows=[]
        for arm in ("old","new","anchor"):
            for k in order:
                v=t.one("transfer",arm=arm,scheme=k)
                rows.append((NAMES[arm], info[k], hit(v), n(v["within_auc"],3),n(v["loss"],4),n(v["brier"],4)))
        add("估计量的可迁移性","换一个对话还能用原来的概率吗",
            "首评和复测可能有不同的宽严程度。先把首评的概率曲线原样用于复测，再比较校正尺度、单独校准和两次结果平均。",
            table(["版本","使用办法","两组命中","同分类 AUC","对数损失","Brier"],rows,"dense")+
            f"""<p>此页限制到两轮、三版共六次均有分的同一集合。对齐尺度只用 2020 年首评和复测各自的初评分均值与标准差，按相同的标准化偏离量换算，保留复测的排序。</p>
            <p>两次平均按每篇文章各自的预测概率取等权平均，不能通过挑选预测正确的那次来合并。两次独立评阅也会增加阅读成本。Brier 分数是概率与真实二元结果之差的均方，越低越好。</p>
            <p class="accent">{note("transfer")}</p>""")
    if not demo and not (OUT/"papers.csv").exists():return
    source=OUT if not demo else t.source.parent/"demo-grades"
    grades=Tables(source)
    methods={"old":"原版","new":"v2.1","level":"成果分级"}
    def metrics(a,sample="common",field="全部"):
        return grades.one("metrics",sample=sample,arm=a,field=field)
    d=grades.one("contrasts",sample="old_level",arm="level",reference="old")
    base=metrics("old","old_level")
    test=metrics("level","old_level")
    sub=[]
    count=[]
    for a in ARMS:
        r=metrics(a)
        sub.append((methods[a],hit(r),pct(r["accuracy"]),n(r["gap"]),n(r["within_auc"],3),n(r["loss"],4)))
        j=grades.one("concentration",arm=a,unit="journals")
        p=grades.one("concentration",arm=a,unit="papers")
        ties=grades.one("ties",arm=a)
        count.append((methods[a],n(p["width80"]),pct(p["fraction"]),n(j["width80"]),
                      j["count"]+"/"+j["n"],pct(ties["rate"])))
    add("额外留出样本 · 2022","先判断成果等级，再换算分数",
        "第一轮三版的匿名分数仍有集中现象。在查看期刊答案之前，另选 480 篇新论文，检验固定等级能否扩大分差并保留区分能力。",
        """<h2>固定七个刻度</h2>
        <p>三名新的评阅者分别使用原版、v2.1 和成果分级版，重读同一批 240 篇校准文章与 480 篇新的 2022 年检验文章。仍保持每个主分类两组等额。这里的第三版与前文的自由打分候选版不同。</p>"""+
        table(["等级","0","1","2","3","4","5","6"],[("分值","0","25","45","60","75","90","100")])+
        """<p>逐项先选择证据等级。例如，知识增量的 3 级为明确的局部补充，4 级为独立可用的进展，5 级为关键判断或能力发生改变。先固定等级再按原始权重加权，不在两级之间插值。证据不足仍然弃评。</p>
        <h2>三版共同样本</h2>"""+
        table(["提示词","判对 / 总数","准确率","中位数差","同分类 AUC","对数损失"],sub)+
        table(["提示词","论文宽度","最密占比","刊中位数宽度","最密刊数","同分类平分"],count,"narrow")+
        f"""<p class="small">宽度和最密占比与第 4 页定义相同。平分率是同分类跨组论文对中原分相等的比例。所有候选版本均在这批论文上重新独立评分。</p>
        <p>只比较原版和分级版，有 {d["n"]} 篇共同有分。两组原分中位数差由 {n(base["gap"])} 分变为 {n(test["gap"])} 分，差值为 {n(d["gap"],2,True)} 分，95% 区间为 {ci(d,"gap",2)} 分。</p>
        <p class="accent">{note("level_lead")}</p>""")
    arr=[]
    for field in FIELDS:
        z=[metrics(a,"field",field) for a in ARMS]
        arr.append([field,z[0]["n"],*[n(r["gap"],1) for r in z],*[n(r["within_auc"],3) for r in z]])
    add("2022 年独立检验 · 领域比较","分差变化能否转化为预测收益",
        "前三列分数是 A 或 B 组减 C 组的中位数差，末三列为同分类 AUC。分差的单位为分，AUC 的随机水平为 0.5。",
        table(["研究方向","篇数","原版","v2.1","分级","原版","v2.1","分级"],arr,"dense")+
        f"""<h2>按事先写下的判据核对</h2>
        <p>目标是中位数差达到 10 分，且比原版增加的配对区间完全高于零。要声称排序与概率都改善，还需 AUC 差的区间高于零，对数损失差的区间低于零。</p>
        <p>分级版减原版的同分类 AUC 差为 {n(d["within_auc"],4,True)}，95% 区间为 {ci(d,"within_auc",4)}。平均对数损失差为 {n(d["loss"],4,True)}，区间为 {ci(d,"loss",4)}。分级版改对 {d["gains"]} 篇，也把 {d["losses"]} 篇改错。</p>
        <p>若只考虑作为另一把刻度，项目预先将 0.03 作为两项统计的容忍度。要排除较大的性能损失，AUC 差下限须高于 −0.03，损失差上限须低于 +0.03。</p>
        <p class="accent">{note("level_effect")}</p>""")
    p=(source/"figures"/"journals.svg").read_text(encoding="utf8")
    add("2022 年独立检验 · 逐刊","固定等级下的期刊分布",
        "各行是同一批有分的 2022 年文章。左、中、右三列依次为原版、v2.1 和物理成果分级版。横轴范围统一，点为中位数，横线为四分位区间。",
        '<div class="art">'+p[p.index("<svg"):]+'</div>'+
        f"""<p class="small">{note("level_journals")}　<a href="{REPO}/blob/main/docs/levels-protocol.zh.md">预设判据</a>　<a href="{REPO}/blob/main/results/levels/papers.csv">本轮逐篇结果</a></p>""","journals")

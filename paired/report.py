"""Print one A4 study digest, using CSVs and locally generated, vector-only figures."""
from __future__ import annotations
import argparse
from html import escape
import json
import math
from pathlib import Path
import statistics as st

from paper_eval.catalog import ROOT,rows
from paired.draw import BATCHES,OUT,HERE
from paired.journals import FOCUS
from scripts.print_report import CSS,REPO,han_css,page,table

NAMES=dict(old="原版",new="v2.1",anchor="证据分档",topic="仅主题")
FIELDS=list(dict.fromkeys(r["field"] for r in rows(HERE/"design.csv")))
TITLE="物理论文评分的同篇盲测"
EXTRA="""
.forest .art{width:168mm;margin-left:auto;margin-right:auto}
.journals .art{width:161mm;margin-left:auto;margin-right:auto}
table.dense th,table.dense td{padding:4px 5px;font-size:9.65pt}
section:has(table.left.narrow) td,section:has(table.left.narrow) th{padding:3px 5px;font-size:9.6pt}
section:has(table.left.narrow) h2{margin-top:12px}
.excerpt{border-top:1px solid #b4bfcd;margin-top:14px;padding-top:8px}
.excerpt h2{margin-top:6px}
span.eq{white-space:nowrap;font-family:Arial,ReviewHan,sans-serif}
.tabular td{font-variant-numeric:tabular-nums}
"""

def n(x,d=2,sign=False):
    if x is None or x=="":return "—"
    return format(float(x),("+" if sign else "")+"."+str(d)+"f").replace("-","−")


def pct(x):
    return n(100*float(x),1)+"%"


def ci(r,k,d=3):
    return " 至 ".join(n(r[k+suffix],d) for suffix in ("_lo","_hi"))


def hit(r):
    return f'{r["correct"]}/{r["n"]}'


class Tables:
    def __init__(self,source):
        self.source=source
        self.tables={}
    def all(self,stem,**kw):
        if stem not in self.tables:self.tables[stem]=list(rows(self.source/(stem+".csv")))
        return [r for r in self.tables[stem] if all(r[k]==v for k,v in kw.items())]
    def one(self,stem,**kw):
        a=self.all(stem,**kw)
        if len(a)!=1:raise ValueError((stem,kw,len(a)))
        return a[0]
    def metric(self,arm,subset="common",reader="codex",field="全部"):
        return self.one("metrics",reader=reader,sample=subset,field=field,arm=arm)
    def delta(self,arm,ref="old",subset="common",reader="codex",field="全部"):
        return self.one("contrasts",reader=reader,sample=subset,field=field,arm=arm,reference=ref)
    def image(self,name):
        f=(self.source/"figures"/"codex"/(name+".svg")).read_text(encoding="utf8")
        return '<div class="art">'+f[f.index("<svg"):]+"</div>"


def report(t,notes,demo=False):
    pages=[]
    def note(k):return escape(notes.get(k,"排版预检，数据由测试程序构造。"))
    def add(tag,title,lead,body,css=""):
        if demo:tag="排版样本 / "+tag
        pages.append(page(len(pages)+1,tag,title,lead,body,css))
    from venue.report import begin,extra as venue_extra
    begin(add,notes,demo)
    m=t.metric
    o,b,c=[m(arm) for arm in BATCHES]
    first=t.delta("new",subset="old_new")
    anchor=t.delta("anchor",subset="old_anchor")
    def overview(reader="codex",kind="common"):
        vals=[]
        for arm in BATCHES:
            r=m(arm,kind,reader=reader)
            vals.append([NAMES[arm],hit(r),pct(r["accuracy"]),n(r["gap"]),n(r["within_auc"],3),n(r["loss"],4)])
        return table(["完整提示词","判对 / 总数","准确率","中位数差","同分类 AUC","对数损失"],vals)
    add("同一批文章，分别评阅",TITLE,note("lead"),
        f"""<p>主检验在 12 个方向内等额抽取两组期刊。每篇材料分别交给三名互不交流的评阅者，每名评阅者只读一版提示词。2020 年校准，2023 年留出。</p>
        <h2>三版首评的共同样本</h2>"""+overview()+
        f"""<p class="small">中位数差为 A 或 B 组减 C 组，单位为分。AUC 衡量同一主分类中的排序能力，越高越好。对数损失衡量概率预测的误差，越低越好。</p>"""+
        t.image("distributions")+
        """<p class="small">从左至右依次为原版、v2.1、证据分档版。横轴是首版初评分 q，纵轴为本组不超过该分值的论文比例。蓝色表示 A 或 B 组，绿色表示 C 组。</p>"""+
        f"""<h2>这次比较能说明什么</h2><p>{note("conclusion")}</p>
        <p class="accent">{note("recommendation")}</p>""")
    coverage=[]
    for arm in BATCHES:
        d=t.all("coverage",reader="codex",arm=arm)
        def take(part,stage):return next(x for x in d if x["panel"]==part and x["split"]==stage)["scored"]
        coverage.append([NAMES[arm],take("main","fit"),take("main","holdout"),take("scope","fit"),
                         take("scope","holdout"),sum(int(x["abstain"]) for x in d)])
    add("材料和分母","如何比较三份完整提示词",
        "936 篇首版论文互不重复，覆盖 34 刊和 26 个 arXiv 主分类。每个版本都读取整份提示词，执行各版的匿名批量初评。",
        """<h2>期刊组别如何设定</h2>
        <p>A 组为 Nature 和 Science。B 组为 PRL、PRX、Nature Physics、Nature Astronomy、ApJL、PRX Quantum、Nature Communications、Science Advances。C 组为其余 24 刊，包括 PRD、JHEP、JCAP、ApJ、A&amp;A 和 MNRAS。这是编辑定位假设，不代表官方分区。</p>
        <p>主组每个方向各抽 20 篇校准、40 篇检验。同一个主分类内两侧各半，因此单靠方向没有优势。同层三刊另抽 216 篇。每轮评分完成后才拟合概率，封存概率后再核对刊名。</p>
        <h2>首轮达到评分要求的篇数</h2>"""+
        table(["版本","主组 / 240","主组 / 480","三刊 / 72","三刊 / 144","弃评"],coverage)+
        """<p>每篇有 10 至 12 段来自首版 PDF 的匿名材料，保留结果、方法、比较和限制。24 篇另做长正文核查，不重复计篇。</p>
        <h2>哪些权重发生变化</h2>"""+
        table(["项目","原版","v2.1","分档版","物理依据"],[
            ("S 问题重要性","25%","22%","25%","原有判断受阻的后果"),
            ("I1 前序差异","8.75%","8%","8.75%","独立查新后才评"),
            ("I2 跨过的障碍","3.5%","4%","3.5%","需要解决的实际困难"),
            ("I3 知识或能力增量","19.25%","24%","19.25%","哪些物理答案发生改变"),
            ("I4 成立范围","3.5%","4%","3.5%","条件及推广边界"),
            ("V 成果用途","20%","21%","20%","结果能支持的后续步骤"),
            ("D 设计适切性","13%","13%","13%","方法与主张是否相配"),
            ("H 同期需求","5%","2%","5%","独立资料核实后才评"),
            ("P 清晰度","2%","2%","2%","原文证据能否定位")],"left narrow")+
        """<p class="accent">初评统一不计 I1 和 H。其余七项按列加权，原版和分档版除以 86.25%，v2.1 除以 90%。不把初评分填入完整的发表时质量、当前价值或可信度表。</p>""")
    matrix=[]
    for arm,key,version in (("old","原版","原版"),("old_rescored","原版","v2.1"),
                              ("new_rescored","v2.1","原版"),("new","v2.1","v2.1")):
        r=m(arm,"old_new")
        matrix.append((key,version,hit(r),n(r["gap"]),n(r["within_auc"],3),n(r["loss"],4)))
    parts=[]
    for key,label,d in [("gap","中位数差",2),("within_auc","同分类 AUC",4),("loss","对数损失",4)]:
        r=t.one("decomposition",reader="codex",metric=key)
        parts.append([label,n(r["total"],d,True),n(r["weight"],d,True),n(r["rating"],d,True)])
    weight=t.one("changes",reader="codex",type="weight")
    rating=t.one("changes",reader="codex",type="rating")
    add("配对检验与影响分解","换权重能改变多少",
        f'只比较原版和 v2.1 时有 {first["n"]} 篇共同有分。v2.1 相对原版的平均对数损失变化为 {n(first["loss"],4,True)}，配对 95% 区间为 {ci(first,"loss",4)}。',
        """<h2>先分开评阅，再交叉计算</h2>
        <p>每一行都只用 2020 年同口径分数拟合校准曲线，再检验同一批 2023 年论文。比较第一行和第二行只改变权重。第一行和最后一行比较两套完整评阅。</p>"""+
        table(["分项来源","权重","判对 / 总数","中位数差","同分类 AUC","对数损失"],matrix)+
        f"""<p>以 0.5 为分组概率阈值，v2.1 把原版的 {first["gains"]} 篇错误改对，也把 {first["losses"]} 篇正确改错。两版对数损失的比较仍以预定的配对检验为准。</p>
        <h2>把版本差异分成两部分</h2>"""+
        table(["变化指标","完整差值","换权重","换分项"],parts)+
        f"""<p>先换权重再换分项，或先换分项再换权重，对两条路径取平均。每篇因权重变化产生的绝对分差中位数为 {n(weight["mad"],3)} 分，因分项变化产生的为 {n(rating["mad"],3)} 分。后者同时包含评阅说明、上下文和顺序的影响。</p>
        <h2>为什么上轮直接换权重效果很小</h2>
        <p>两组归一化权重之和均为一。因此当各项分数相同，任何换权重都不影响总分。若七项最大值与最小值之差为 R，两套权重带来的总分变化不超过 0.0526571 R。当 R 为 10 分时，上界仅为 0.527 分。</p>
        <p>上轮 323 篇的分项固定后，绝对变化的中位数为 0.070 分，最大值为 0.864 分。34 刊中位数仍有 29 个处在同一个宽 10 分的区间。</p>
        <p class="accent">{note("weights")}</p>""")
    sdata=[]
    for arm in BATCHES:
        paper=t.one("concentration",reader="codex",arm=arm,unit="papers")
        venue=t.one("concentration",reader="codex",arm=arm,unit="journals")
        sdata.append([NAMES[arm],n(paper["width80"]),pct(paper["fraction"]),n(venue["width80"]),f'{venue["count"]}/{venue["n"]}'])
    components=[]
    for item,label in (("S","问题重要性"),("I2","跨过的障碍"),("I3","知识增量"),("I4","范围"),
                       ("V","用途"),("D","设计"),("P","清晰度")):
        rs=[t.one("components",reader="codex",item=item,arm=a) for a in BATCHES]
        components.append([item+" "+label,*[n(r["gap_mean"],1) for r in rs],*[n(r["auc"],3) for r in rs]])
    add("分差和排序","哪些分数真正拉开了",
        "分别看每篇论文和每本期刊。中间 80% 的宽度取第 90 与第 10 百分位之差。最密 10 分表示任一宽度为 10 分的区间最多能容纳多少样本。",
        table(["版本","论文宽度","论文最密占比","刊中位数宽度","刊中位数最密"],sdata)+
        f"""<h2>用相同论文检验证据分档版</h2>
        <p>与原版共同可评分的 {anchor["n"]} 篇里，两组中位数差的变化为 {n(anchor["gap"],2,True)} 分，区间为 {ci(anchor,"gap",2)} 分。相同主分类内的 AUC 变化为 {n(anchor["within_auc"],3,True)}，区间为 {ci(anchor,"within_auc")}。对数损失变化为 {n(anchor["loss"],4,True)}，区间为 {ci(anchor,"loss",4)}。</p>
        <p>{note("spread")}</p>
        <h2>分项的区分能力</h2>
        <p class="small">前三列分数是 A 或 B 组减 C 组的均值差，后三列是单项分数在全部主组论文中的 AUC。单项能区分组别，仍可能与其他项目携带相近的信息。</p>"""+
        table(["分项","原版差","v2.1 差","分档差","原版","v2.1","分档版"],components,"narrow")+
        f"""<h2>分差以外还要检查什么</h2>
        <p>用合并组内标准差衡量均值差，原版为 {n(o["standardized_gap"])}，v2.1 为 {n(b["standardized_gap"])}，分档版为 {n(c["standardized_gap"])}。等比例拉伸不能改变这个指标，也不能改变排序。</p>
        <p class="accent">{note("items")}</p>""")
    lines=[]
    for f in FIELDS:
        z=[m(k,"field",field=f) for k in BATCHES]
        lines.append([f,z[0]["n"],*[hit(r) for r in z],*[n(r["within_auc"],3) for r in z]])
    add("分领域结果","十二个方向的实际命中与排序",
        "每个方向原定 40 篇，两组各 20 篇。三版在同一批有分论文中比较。前三列成绩为命中篇数与分母，末三列为同分类 AUC。",
        table(["研究方向","篇数","原版","v2.1","分档","原版","v2.1","分档"],lines,"dense")+
        f"""<h2>怎样比较一个领域中的两篇文章</h2>
        <p>先限定相同的 arXiv 主分类，分别抽取一篇 A 或 B 组和一篇 C 组文章。前者得分较高计 1，平分计 0.5，反向计 0。再按预定样本量对各主分类加权。</p>
        <p>{note("fields")}</p>
        <h2>样本量与基线</h2>
        <p>同一分类中两侧原定篇数相等。只看主分类无法在这项设计里取得稳定优势。样本少时，一两篇错例就可以改变版本排序。各方向结果用于找出需要重点复查的领域。</p>
        <p class="accent">领域内给两侧论文同时加上或减去一个常数不会改变任何相对次序。本次用同一分类直接对照，保留论文原分，所有版本均采用各自的全局校准曲线。</p>""")
    add("分领域区间","分数间距和错序能否同时改善",
        "左图为两组论文的原分中位数差，右图为主分类内排序能力。三种颜色沿用同一版本。横线为按同篇配对重抽的 95% 区间。",
        t.image("fields")+
        f"""<p>左侧横轴的零点表示两组中位数相同，右侧 0.5 表示随机排序。每次在主分类和实际组别组成的格子中有放回地重抽论文，保持三版同篇配对。共重抽 5,000 次。</p>
        <p>{note("uncertainty")}</p>
        <p class="accent">图中区间对应各自的估计量。要判断两版的差别，须直接看同篇差值的区间。分项、分类和误差详见<a href="{REPO}/blob/main/results/paired/contrasts.csv">配对结果表</a>。</p>""","forest")
    add("34 刊的实际分布","期刊之间有多大重叠",
        "各行只用同一批有分论文。从左至右为原版、v2.1、证据分档版，三列共用同一横轴范围。点为中位数，横线为第 25 至 75 百分位。",
        t.image("journals")+f"""<p class="small">括号为检验篇数。四分位区间描述刊内不同论文的分布，不能解释成同篇评分误差。排序先按定位组，再按刊名代码。{note("journals")}</p>""","journals")
    journal_data=[]
    for j,k in FOCUS:
        z=t.all("journal_pairs",reader="codex",pair=j+"/"+k)
        if not z:continue
        v={r["arm"]:r for r in z}
        journal_data.append([j+" / "+k,z[0]["n_first"]+" / "+z[0]["n_second"],
                        *[n(v[x]["auc"],3) for x in BATCHES],n(v["anchor"]["mean_gap"],1,True)])
    scope=[]
    for name in ("物理三刊","天文三刊","all"):
        z=[t.one("scope",reader="codex",group=name,arm=k) for k in (*BATCHES,"topic")]
        scope.append(["合计" if name=="all" else name,*[hit(r) for r in z]])
    add("刊名与读者方向","限定具体期刊时，分数能告诉我们什么",
        "每对期刊只比较相同主分类的论文。AUC 表示第一刊论文分数更高的比例，平分算半。末列是分档版在这些配对中的平均分差。",
        table(["第一刊 / 第二刊","两刊篇数","原版","v2.1","分档版","分差"],journal_data,"dense")+
        f"""<p>按同分类内可比的论文对数加权。同一篇论文可用于多对，不能把论文对数当作独立样本数。PRX 和 PRL 同属 B 组，两刊没有事先规定的高低。</p>
        <h2>专业刊之间的三选一</h2>
        <p>在新的同层样本中，各主分类内三刊等额。物理为 PRD、JHEP、JCAP，天文为 ApJ、A&amp;A、MNRAS。均匀猜测的期望命中率为 33.3%。主题列只用历史摘要训练的英文用词模型。</p>"""+
        table(["样本","原版","v2.1","分档版","仅主题"],scope)+
        f"""<p class="accent">{note("scope")}</p>""")
    if t.all("metrics",reader="repeat"):
        pairs=t.all("cross_reader")
        mat=[]
        for r in pairs:
            mat.append([NAMES[r["arm"]],r["n"],n(r["correlation"],3),n(r["median_abs"]),n(r["mae"]),pct(r["classification_agreement"])])
        long_rows=[]
        for reader,tag in (("codex","首评"),("repeat","复测")):
            for k in BATCHES:
                group=[r for r in t.all("long",reader=reader,arm=k) if r["change"]]
                v=[float(r["change"]) for r in group]
                if not v:continue
                long_rows.append([tag+" "+NAMES[k],len(v),n(st.median(abs(u) for u in v)),n(st.mean(v),2,True),
                                sum(int(r["short_hit"]) for r in group),sum(int(r["long_hit"]) for r in group)])
        add("独立重评与阅读深度","换一名评阅者后结果如何",
            "第二轮采用三个新的 Codex 上下文，分别只读一种提示词。每篇材料内容不变，编号和顺序重新打乱。两个轮次各自拟合概率模型。",
            overview("repeat")+
            f"""<p>{note("repeat")}</p>
            <h2>同一版本，两轮逐篇对照</h2>"""+
            table(["版本","篇数","相关系数","绝对差中位数","平均绝对差","分组一致率"],mat,"dense")+
            """<h2>24 篇预选长正文</h2>
            <p>各领域每组预选一篇。在同一次评阅末尾增加正文和附录，仍按七项评分。平均变化为长材料减短材料。两列命中数都只计长短均能评分的文章。</p>"""+
            table(["轮次与版本","有分","绝对差中位数","平均变化","短篇命中","长篇命中"],long_rows,"dense")+
            """<p class="accent">两次独立上下文使用同一模型家族，仍可能共有知识和偏差。长正文重读还可能保留对前文的记忆。这些结果不等同于独立研究者之间的一致性。</p>""")
    from levels.report import extra
    extra(add,t,notes,demo)
    venue_extra(add,notes,demo)
    case_html=""
    for d in notes.get("cases",[]):
        assert d["url"].startswith("https://arxiv.org/")
        case_html+=f'<div class="excerpt"><h2>{escape(d["heading"])}</h2><p><a href="{escape(d["url"])}">{escape(d["label"])}</a>　{escape(d["text"])}</p></div>'
    add("同篇证据复核","把分差追溯到具体的物理判断",note("caselead"),
        case_html+f"""<p class="accent">原文与推导见<a href="{REPO}/blob/main/docs/paired-physics.zh.md">三项长正文复核</a>和<a href="{REPO}/blob/main/docs/venue-physics.zh.md">八项首版核查</a>。案例按评阅中发现的疑点选取，不能据此估计总体出错率。</p>""")
    conversions=[]
    for k in BATCHES:
        v=json.loads((t.source/"codex/models.json").read_text())[k]
        z=v["score"]
        def p_for(q):
            a=z["intercept"]+z["coef"][0]*(q-z["center"][0])/z["scale"][0]
            return n(100/(1+math.exp(-a)),1)
        conversions.append([NAMES[k],n(v["reference"][0],1)+" 至 "+n(v["reference"][-1],1),
                            *[p_for(q) for q in (70,75,80,85,90)]])
    add("实际使用与边界","如何读一个 80 分的结果",
        "原始评分 q 记录首版内容。在本次等额样本中，另用 J 表示模型预测文章属于 A 或 B 组的概率乘以 100。两种读数应当并列。",
        table(["首评版","训练范围","q = 70","75","80","85","90"],conversions)+
        f"""<p>表格各数为 J。超出各版训练范围属于外推。每版标准化使用本版校准集的均值和总体标准差，随后拟合非负斜率的逻辑回归。同样的原分在不同版本中含义可能不同。</p>
        <p>{note("usage")}</p>
        <h2>高置信判断的代价</h2>"""+
        table(["版本","较高置信命中","覆盖率","全部 480 篇命中"],
              [(NAMES[k],m(k)["high_correct"]+"/"+m(k)["high_n"] if int(m(k)["high_n"]) else "无",
                pct(int(m(k)["high_n"])/int(m(k)["n"])),hit(m(k,"all"))) for k in BATCHES])+
        f"""<p>较高置信取 J ≥ 80 或 J ≤ 20，仅在三版共同有分的主组中统计。最后一列把本版弃评按两组等可能处理，0.5 时归入 A 或 B 组。</p>
        <h2>可以据此作出的判断</h2>
        <p>{note("limits")}</p>
        <p>样本只来自有单一 DOI 的 arXiv 论文。首版可能已经过同行评审，身份线索和训练记忆无法完全排除。分组检验不等同于三层评级、真正的投稿录用率或科学价值核验。</p>
        <p class="accent"><a href="{REPO}/blob/main/docs/paired-protocol.zh.md">预设方案</a>　<a href="{REPO}/blob/main/docs/paired-principles.zh.md">评分和统计公式</a>　<a href="{REPO}/blob/main/docs/paired-reproduce.zh.md">复算说明</a>　<a href="{REPO}/tree/main/results/paired">数据与模型</a></p>""")
    return pages


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--root",type=Path,default=OUT)
    p.add_argument("--demo",action="store_true")
    args=p.parse_args()
    if args.demo:
        assert args.output.resolve().is_relative_to(args.root.resolve()) and args.root.resolve()!=OUT
        notes=dict(cases=[dict(heading="纸面排版核对",url="https://arxiv.org/",label="样例",text="样例文字"*25) for _ in range(4)])
    else:
        assert args.root.resolve()==OUT
        notes=json.loads((HERE/"report_text.zh.json").read_text(encoding="utf8"))
        assert all(notes.get(k) for k in ("lead","conclusion","recommendation","weights","spread",
                     "items","fields","uncertainty","journals","scope","caselead","cases","usage","limits"))
    body="".join(report(Tables(args.root),notes,args.demo))
    if not args.demo:assert "排版预检" not in body
    css=han_css(body)
    assert "ReviewHan" in css
    args.output.write_text('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>'+TITLE+
            '</title><style>'+css+CSS+EXTRA+'</style></head><body>'+body+'</body></html>',encoding="utf8")


if __name__=="__main__":main()

"""Render local HTML for printing the Chinese results digest. No network requests."""
import argparse
import base64
import os
from io import BytesIO
from html import escape
from pathlib import Path

from paper_eval.catalog import RESULTS,ROOT,rows
from paper_eval.matched import OUT

REPO="https://github.com/0923katouC/physics-paper-eval"
title="物理与天文论文评价"
CSS="""
@page{size:A4;margin:0}
*{box-sizing:border-box}
body{font:10.6pt/1.64 "Arial","ReviewHan","Noto Sans CJK SC","Microsoft YaHei","Hiragino Sans GB",sans-serif;
margin:0;color:#141d27;background:white;font-variant-numeric:tabular-nums;-webkit-print-color-adjust:exact}
section{width:210mm;height:296.75mm;padding:14mm 17mm 14mm;display:flex;flex-direction:column;break-after:page}
section:last-child{break-after:auto}
section>div{flex:0 0 auto}
header{border-top:2.4px solid #133e67;display:flex;align-items:center;justify-content:space-between;
font-size:9pt;letter-spacing:.3px;color:#143b61;padding-top:7px}
footer{border-top:1px solid #9cabb6;display:flex;justify-content:space-between;color:#36516a;padding-top:7px;
font-size:9pt;align-items:center;margin-top:auto}
h1{margin:16px 0 10px;font-size:23pt;line-height:1.28;letter-spacing:.02em;font-weight:600}
h2{margin:17px 0 4px;font-size:13pt;font-weight:600;color:#153e69}
p{margin:6px 0 0}
.intro{font-size:12.7pt;line-height:1.6;margin-bottom:10px}
table{border-collapse:collapse;width:100%;margin:10px 0 6px;color:#000;font-size:10pt}
td,th{text-align:right;padding:5.3px 7px;font-weight:400;border-bottom:1px solid #d4dce2;white-space:nowrap}
th{background:#e9eff4;border-top:1px solid #b2c1cf}
th:first-child,td:first-child{text-align:left}
.left td,.left th{text-align:left}
.narrow td,.narrow th{padding:4px 5px;font-size:9.7pt}
.accent{margin-top:14px;border-left:3.2px solid #125485;padding:8px 13px;background:#eff4f8}
a{color:#163f64;text-underline-offset:3px}
.art{text-align:center;margin:13px auto 0}
svg{width:100%;height:auto;display:block}
a,span{overflow-wrap:anywhere}
.badge{font-size:10pt;letter-spacing:1.4px;color:#123e63;margin-top:22px}
.num{font-size:23pt;color:#153e69;line-height:1.45}
.flex{display:flex;gap:17px;margin:16px 0}
.flex>div{flex:1;display:flex;flex-direction:column;border-top:1px solid #8c9ba9;padding-top:5px}
.full .art{width:153mm}
.small{font-size:9.6pt;line-height:1.6}
"""


def han_css(text):
    """Embed just the input characters so a CJK radical cannot alias a Han codepoint."""
    from fontTools import subset
    from fontTools.ttLib import TTFont
    styles=[]
    for weight,variant in ((400,"Light"),(600,"Medium")):
        path=os.getenv(f"REPORT_FONT_{weight}",f"/System/Library/Fonts/STHeiti {variant}.ttc")
        if not Path(path).is_file():
            continue
        font=TTFont(path,fontNumber=1 if path.endswith(".ttc") else 0,recalcTimestamp=False)
        if font["OS/2"].fsType & (2|256|512):
            raise ValueError("Please select a subset-embeddable font")
        wanted={ord(c) for c in text if ord(c)>127}
        task=subset.Subsetter(options=subset.Options(retain_gids=True))
        task.populate(unicodes=wanted)
        task.subset(font)
        stream=BytesIO()
        font.save(stream)
        blob=base64.b64encode(stream.getvalue()).decode("ascii")
        styles.append(f"@font-face{{font-family:ReviewHan;font-weight:{weight};src:url(data:font/ttf;base64,{blob}) format('truetype')}}")
    return "".join(styles)


def table(head,body,cls=""):
    return (f'<table class="{cls}"><thead><tr>'+''.join(f'<th>{escape(str(c))}</th>' for c in head)+
            '</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{escape(str(c))}</td>' for c in r)+'</tr>'
                                           for r in body)+'</tbody></table>')


def art(name):
    t=(RESULTS/"figures"/(name+".svg")).read_text()
    return '<div class="art">'+t[t.index('<svg'):]+'</div>'


def page(num,tag,heading,lead,body,cls=""):
    return f"""<section class="{cls}"><div>
    <header><span>PHYSICS PAPER EVAL　 /　 2026.12</span><span>{tag}</span></header>
    <h1>{heading}</h1><p class="intro">{lead}</p>{body}</div>
    <footer><a href="{REPO}">github.com/0923katouC/physics-paper-eval</a><span>{num:02d}</span></footer></section>"""


def first():
    pages=[]
    pages.append(page(1,"跨领域校准与盲评",title,
        "在 2024 年分层留出组，加入首版内容分后，期刊两组定位的准确率从 65.9% 提高到 80.8%。预测具体刊名仍然困难。",
        """<div class="flex"><div>两组定位<span class="num">261 / 323</span>影响或时效组与专业组</div>
        <div>三组定位<span class="num">242 / 323</span>再区分跨学科综合刊</div>
        <div>刊名首选<span class="num">87 / 323</span>限定 34 本期刊</div></div>
        <h2>怎样读这组数字</h2>
        <p>A 组为 Nature 和 Science。B 组含 PRL、PRX、Nature Physics、Nature Astronomy、ApJL、PRX Quantum、Nature Communications 和 Science Advances。C 组为其余 24 种常规及专业研究期刊，包括 PRD、JHEP、JCAP、ApJ、A&amp;A 与 MNRAS。</p>
        <p>两组判别合并 A 和 B。编辑定位是本次检验的约定。学术贡献、证据可靠性与文章最终去向分别记录。</p>"""+
        art("diagnostics")+"""<p class="small">左图是各组首版初评分的经验累积分布。右图比较模型给出的 A 或 B 组概率与实际比例，误差线为 95% Wilson 区间。开放组只取核实后在 34 刊内的 59 篇。</p>
        <h2>三点结论</h2>
        <p>内容分具有方向之外的区分力。更换权重没有改善主要概率指标。领域修正对部分组别有帮助，但证据不足以认定已消除偏差。</p>
        <p class="accent">判断物理价值需要核对新知识、可复用后果和核心命题。刊名不能证明结论成立，样本中的条件比例也不能当作投稿录用率。</p>"""))
    pages.append(page(2,"评价标准","七项初读与完整深评",
        "先写清研究前后的知识差别，再区分论文实际建立的结果、解释所依赖的假设和后来得到的验证。",
        table(["项目","旧权重","新权重","初读","要核实的内容"],[
        ("S　问题重要性","25%","22%","计入","此前哪个判断受阻"),
        ("I1　前序差异","8.75%","8%","留空","最近的前序结果"),
        ("I2　实际障碍","3.50%","4%","计入","排除混淆或跨过证明难点"),
        ("I3　知识增量","19.25%","24%","计入","已经改变的物理答案"),
        ("I4　成立范围","3.50%","4%","计入","覆盖哪些有效条件"),
        ("V　成果用途","20%","21%","计入","可执行的下一步"),
        ("D　设计适切性","13%","13%","计入","证据能否支持主张"),
        ("H　独立需求","5%","2%","留空","同领域同期的独立依据"),
        ("P　信息清晰度","2%","2%","计入","关键假设和结论可否定位")],"left")+
        """<p>创新项共占 40%，内部 I1、I2、I3、I4 依次为 20%、10%、60%、10%。问题重要性和活跃度的权重下降，目的是让可验证的知识变化主导评阅。该选择属于学术判断。</p>
        <h2>首版正文节选</h2>
        <p>匿名评阅使用首版开头、正文结果、对照或局限。七项可评时计算</p>
        <p class="accent">q = (22 S + 4 I2 + 24 I3 + 4 I4 + 21 V + 13 D + 2 P) / 90</p>
        <p>权重覆盖 90%，并不表示阅读了九成篇幅。独立优先权和同期需求留空。只有摘要或正文关键结果无法定位时弃评。</p>
        <h2>完整深评</h2>
        <p>发表时学术质量与当前学术质量使用同一权重，在同一版本上更换知识截止日期。覆盖至少 70% 且 S、I3、V 可评才能计分。创新项内部覆盖不足 70% 时整组移除。缺失项按实际权重重算，区分不适用与材料不足。</p>
        <p>论文可信度单列。推理、方法、物理自洽、稳健性与可追溯性分别占 25%、30%、20%、22% 和 3%。相关性另报。核心命题先按必要条件判定。次要结果的高分不能使失效命题成立。</p>"""))
    pages.append(page(3,"首轮设计与统计","抽样、封存与揭晓",
        "首轮获取 781 份首版 PDF，777 篇给出七项初评，另有 3 篇综述和 1 篇访谈按原计划保留并弃评。",
        table(["样本","入样","有分","作用"],[("2021–2022 校准组",338,335,"训练与修正"),("2024 分层留出",323,323,"主检验，34 刊"),("2024 开放样本",120,119,"保留名单外项目")],"left")+
        """<p>从 arXiv 第 317 版元数据快照筛出 2019–2024 年物理和天文记录 421,959 条。预筛、单一 DOI 要求与去重后有 274,365 条。大样本用于估计频率，未按篇数换算为全文评价量。</p>
        <p>抽样程序保管刊名。匿名编号混排，评阅者记录各分项、证据与页码。先提交首评，再用训练组拟合，公开 443 个预测向量后揭晓。原始标签与登记核验结果分开保存。</p>
        <h2>主指标与消融</h2>"""+
        table(["输入","两组判对","AUC","对数损失","Brier","首选判对"],[
            (name,r["correct"],f'{float(r["auc"]):.3f}',f'{float(r["logloss"]):.4f}',f'{float(r["brier"]):.4f}',r["top1"])
            for name,r in zip(["频率","方向","分数","方向及旧权重","旧权重和旧修正","方向及新权重","新版主模型","七项拟合"],[r for r in rows(RESULTS/"metrics.csv") if r["sample"]=="test"])],"narrow")+
        """<p>各行分母均为 323。AUC 表示两组各取一篇时的排序能力。两项概率损失越低越好。新版权重与旧版使用同一批分项，比较只能分离换权重的影响。</p>
        <p>相对只看方向，主模型对数损失下降 0.2024。固定拟合参数、按抽样格重抽 2,000 次，差值的 95% 区间为 −0.2433 至 −0.1612。旧权重加旧修正的损失比新版低 0.0018。</p>
        <p class="accent">三组判别仅将 20 篇 A 组文章中的 4 篇判为 A。三组等权召回率为 58.2%。不要把两组成绩套到最顶层的识别任务上。</p>"""))
    pages.append(page(4,"34 刊留出分布","分数重叠决定了预测边界",
        "点为原始初评分中位数，横线为第 25 至第 75 百分位。括号内为留出篇数。砖红、深蓝、深绿分别代表 A、B、C 三组。",
        art("journals")+"""<p class="small">区间描述同刊不同论文的分布。样本按期刊和方向设定配额，小样本不宜解释成排名。PRD、JHEP 和 JCAP 的原分中位数分别为 80.2、80.3 和 79.9。</p>""","full"))
    return pages

def more():
    pages=[]
    pages.append(page(5,"读分数与判据","80 分对应哪些期刊",
        "分层组内有 93 篇的原分处于 78 至不足 82 分。A 或 B 组只占 14.0%，模型平均给出 27.0%。这个分段的概率偏高。",
        table(["原始分","样本数","A 或 B","实测比例","模型平均"],[
            ("低于 70",7,0,"0.0%","0.5%"),("70 至不足 75",23,2,"8.7%","5.0%"),
            ("75 至不足 80",76,6,"7.9%","17.8%"),("80 至不足 85",122,48,"39.3%","44.3%"),
            ("85 至不足 90",90,72,"80.0%","76.6%"),("90 及以上",5,5,"100%","91.9%")],"narrow")+
        """<h2>主分类和分母</h2>
        <p>七项均为 80 时，按引力方向历史频率，首选 PRD 34.8%，名单外合计 31.6%。主分类改为宇宙学，首选变成 MNRAS 27.0%。若先限定 PRL 与 PRD 两刊各半，原引力算例改为 PRL 40.5%、PRD 59.5%。</p>"""+
        table(["两刊等先验","分母","命中","平衡准确率","达到 80% 后"],[
            ("PRL / PRD",72,53,"71.0%","23 / 25"),("ApJL / ApJ",26,19,"72.0%","无"),
            ("JHEP / JCAP",40,19,"47.5%","无"),("PRD / JHEP",46,23,"50.6%","无"),
            ("PRD / JCAP",46,23,"50.0%","无"),("PRX / PRL",61,31,"49.4%","5 / 12")],"narrow")+
        """<p>平衡准确率对两刊各自的命中率取平均。PRL / PRD 的明确倾向只覆盖 25/72，不能把 23/25 当作全样本表现。</p>
        <h2>开放样本的实际覆盖</h2>
        <p>120 个 DOI 中有 3 篇会议文章。其余 117 篇期刊文章只有 59 篇落在 34 刊内。具体刊名首选命中 22/117，前三 45/117。只看方向命中 18/117 和 44/117。</p>
        <p class="accent">早先按 DOI 字符串匹配，全部 120 条中的首选为 20 篇。核对出版登记后补回 7 条 APS 刊名，增加了 2 次首选命中。概率向量未变，未将猜中“其他”算作猜中刊名。</p>"""))
    pages.append(page(6,"跨领域比较","哪些差异能归因于领域",
        "同一物理判断改变多少，是跨领域的共同评分依据。量子、凝聚态和天文样本中的期刊组合不同，不能按整体中位数推断领域优劣。",
        table(["领域","留出","原分中位数","原分 AUC","两组判对","刊名首选"],
        [(name,n,q,auc,k,j) for name,n,q,auc,k,j in [
            ("天文与宇宙学",111,"81.2","0.820",89,20),("引力",39,"80.7","0.879",31,13),
            ("高能",46,"81.8","0.887",34,12),("凝聚态与材料",46,"84.0","0.927",38,16),
            ("量子与原子光学",40,"84.5","0.954",35,11),("核物理",13,"82.9","0.690",9,5),
            ("统计、流体与非线性",19,"80.4","0.933",18,6),("其他物理",9,"78.3","0.625",7,4)]],"narrow")+
        """<h2>同刊校准</h2>
        <p>在校准组的共同参照刊中比较各方向中位数。每格至少四篇，至少三刊的差值同号才调整。跨刊取中位差，再乘以 n/(n+30)，n 为该方向在合格参照刊的篇数，幅度不超过两分。天文减 0.245 分，引力加 0.749 分，高能减 0.723 分。其他方向保留原分。</p>
        <p>在 PRD、JHEP、JCAP 和 PRL 中，三个领域相对本刊中心的平均绝对偏差从 1.66 降到 1.34 分，变化区间为 −0.44 至 +0.12 分。只比较天文和高能，四刊中三刊反而扩大了差异。主模型与未修正模型的对数损失差也未排除零。</p>
        <h2>重评和时间筛选</h2>
        <p>60 篇更换随机编号再读，59 篇两轮可评分。绝对差中位数为 0.54 分，第 90 百分位为 1.30 分。两次来自同一个 AI，可能共享记忆，无法代表独立评阅者分歧。</p>
        <p>分层留出组中，若限首版早于期刊上线、首页无发表标记且没有已知身份线索的 206 篇，主模型判对 161 篇（78.2%），只看方向为 139 篇。</p>
        <p class="accent">日常解读优先给出原始分，领域比较分只作敏感性参考。以特定研究任务的前序基准核对增量，不能强制不同方向同分布。</p>"""))
    pages.append(page(7,"2025 年独立样本","同一方向内，分数与主题各有何用",
        "在每个主分类内等额抽取四本期刊。高能与引力 144 篇，候选为 PRL、PRD、JHEP、JCAP。天文 160 篇，候选为 ApJL、ApJ、A&A、MNRAS。",
        """<p>使用 2019–2022 年的 54,404 篇摘要，训练八个按主分类区分的英文词频模型。预先去除刊名、发表用语与常见格式词，并统一部分拼写。待测信息只来自去标识的首版正文节选。该模型只评估主题与刊物的匹配。</p>"""+
        table(["预测依据","首选 / 304","前三 / 304","对数损失","Brier"],
         [("等可能期望",76,228,"1.3863","0.7500"),("分数",99,249,"1.3385","0.7287"),
          ("主题",101,267,"1.5036","0.8083"),("直接合并",109,268,"1.4465","0.7819")])+
        """<p>把两种概率相乘并归一化，首选多命中 10 篇，准确率差的 95% 区间为 −2.96 至 +9.21 个百分点。对数损失反而增加 0.1080（+0.0222 至 +0.1999）。</p>
        <h2>主题能分辨哪类刊物</h2>"""+
        table(["限定两刊","分数","主题","直接合并"],
         [("JHEP / JCAP","32 / 72","54 / 72","54 / 72"),("PRL / PRD","50 / 72","40 / 72","46 / 72"),
          ("ApJL / ApJ","47 / 80","47 / 80","49 / 80"),("A&A / MNRAS","50 / 80","46 / 80","46 / 80")])+
        """<p>同方向内 JHEP 和 JCAP 的研究问题有差别，分数分布却高度重叠。加入主题后两刊判别有改善，PRL 和 PRD 上的结果则相反。</p>
        <h2>重新估计两种证据的影响</h2>
        <p>直接合并有 29 次给首选至少 80% 的概率，只有 15 次正确。用 2025 年结果拟合两个非负指数，使每刊的概率与分数概率的 a 次幂、主题概率的 b 次幂之积成正比。</p>
        <p class="accent">高能与引力取 a = 1.0879、b = 0.3762。天文取 a = 0.8571、b = 0.3166。只改变四刊预测，学术权重原样保留。校准效果留待新年份检验。</p>"""))
    pages.append(page(8,"2026 年上半年时间留出","校准后四刊首选命中 40.4%",
        "204 篇里 1 篇综述弃评。其余 203 篇的首选从直接合并的 73 篇提高至 82 篇，95% 命中率区间为 33.9%–47.3%。",
        table(["方法","首选","前三","对数损失","平均首选概率"],[
            ("仅分数",60,169,"1.3344","33.7%"),("仅主题",76,178,"1.4661","57.4%"),
            ("直接合并",73,181,"1.4055","57.5%"),("校准后",82,178,"1.2462","40.2%")])+
        """<p>主指标是校准后减直接合并的四分类对数损失。差值为 −0.1593（−0.2277 至 −0.0886），相对于仅分数为 −0.0881（−0.1276 至 −0.0499）。校准后前三少命中 3 篇，首选概率均低于 80%。</p>
        <h2>不同方向的留出表现</h2>"""+
        table(["主分类","首选命中","前三命中","对数损失"],
            [(r["sample"],f'{r["correct"]} / {r["n"]}',f'{r["top3"]} / {r["n"]}',f'{float(r["logloss"]):.3f}')
             for r in rows(RESULTS/"validation/metrics.csv")
             if r["arm"]=="calibrated" and r["sample"].startswith(("astro-ph","hep-","gr-qc"))],"narrow")+
        """<p>高能与引力组首选 35/83，天文组 47/120。只在特定两刊中归一化，JHEP 与 JCAP 判对 30/41，PRL 与 PRD 为 30/42，ApJL 与 ApJ 为 40/60，A&amp;A 与 MNRAS 为 36/60。</p>
        <p>只保留首版先于上线、没有已知身份线索且首页未触发标记的 105 篇，校准首选 45 篇，未校准为 39 篇。</p>
        <p class="accent">这组样本没有 Nature 或 Science。把 PRL 和 ApJL 合为一组时，其余专业刊占 152/203。按组判断得 158/203。务必把多数基线与准确率一起读。</p>"""))
    pages.append(page(9,"物理价值与使用边界","哪些成果经得起后续检验",
        "一个结果是否支持某个物理判断，要回到观测、推导和独立验证。证据充分时更新命题状态，保留对原版已经完成部分的记录。",
        """<h2>一个理论方法怎样获得实际用途</h2>
        <p><a href="https://arxiv.org/abs/2411.16855">2411.16855</a> 在自旋一阶用世界线平移恢复克尔运动的可分离性，初评分 88.9。<a href="https://arxiv.org/abs/2603.12189">后续通量计算</a>显示，低偏心率、低倾角及较大半通径下相关近似更可靠。应分开记录原来的解析结果和后续近似的准确范围。</p>
        <h2>方法贡献与刊名分离</h2>
        <p><a href="https://arxiv.org/abs/2406.05081">2406.05081</a> 用注入回收展示脉冲星噪声先验对公共信号的影响，初评分 87.6。首选为 PRL，实际为 ApJS。其贡献是提供新的先验敏感性检验。评阅者不能因刊名猜错而把有效检验改成低分。</p>
        <h2>信号出现与来源确定分开</h2>
        <p><a href="https://arxiv.org/abs/2408.16608">2408.16608</a> 的高红移发射线得到<a href="https://arxiv.org/abs/2603.18775">加深观测</a>支持。连续谱形状的变化仍影响中性氢柱密度推断。类似地，BICEP2 的偏振测量与原初张量模式归因具有不同的证据状态。</p>
        <h2>计算规模与知识增量分开</h2>
        <p><a href="https://arxiv.org/abs/2510.26663">2510.26663</a> 的潮汐瓦解计算提高分辨率后，近心耗散降低超过两个数量级。这个变化动摇了一种圆化机制。评分依据在于原本可行的解释发生改变。</p>
        <h2>同一对象仍有不同解释</h2>
        <p>对星际天体 3I/ATLAS，<a href="https://arxiv.org/abs/2507.05318">种群模型</a>提出厚盘起源，<a href="https://arxiv.org/abs/2509.07678">轨道回溯</a>也允许薄盘起源。<a href="https://arxiv.org/abs/2601.22034">后续红外谱</a>测得挥发物释放率，不能直接替代原始成分或出生位置的推断。</p>
        <h2>使用边界</h2>
        <p>三轮合计 1,289 篇，1,284 篇有初评分。首轮开放组保留了 3 篇会议文章。未对全部论文复现推导、独立查新或追踪全部后续文献。三轮都是同一名 AI 的回顾性遮蔽测试，首版也可能已过审。引用排序只能描述传播。不能据此给真实物理价值、正确性或投稿录用率标出准确概率。</p>
        <p class="accent"><a href="https://github.com/0923katouC/physics-paper-eval/blob/main/docs/reproduce.zh.md">复算说明</a>　　<a href="https://github.com/0923katouC/physics-paper-eval/blob/main/docs/evidence.zh.md">物理证据与文献</a>　　<a href="https://github.com/0923katouC/physics-paper-eval/blob/main/prompts/predict.zh.md">期刊预测提示词</a></p>"""))
    usage=[r for r in rows(RESULTS/"usage_metrics.csv") if r["sample"]=="primary"]
    names={"V":"成果用途 V","q":"初评分 q","I3":"知识增量 I3","AB":"期刊组别 A 或 B"}
    pages.append(page(10,"追加检验 · 后续证据","后来如何使用这项研究",
        "对 89 篇有明确后续引用的论文，首版用途分尚不能可靠区分实际使用或直接检验与一般背景。用期刊组别区分同样困难。",
        """<h2>从一条引用回到物理问题</h2>
        <p>三轮期刊检验完成后，另行确定引用检验规则。在两篇首版至少相隔 90 天的有分期刊文章中，按 DOI 或 arXiv 编号匹配到 158 对。隐藏前文分数，阅读后文的正文和附录，记录用途及证据页码。</p>
        <p>每篇前文在判读前按散列顺序选一篇后文，避免高频论文反复计入。89 对中，22 对实际采用前文的数据、方法或结果，7 对直接比较结论，60 对只作背景。直接比较也包括发现不一致的情况。</p>
        <h2>前文评分能否分辨引用用途</h2>
        <p>从实际采用或直接比较组与背景组各抽一篇，前者分数较高的比例记作 AUC，平分计半。0.5 对应随机排序。</p>"""+
        table(["前文指标","前文数","实际采用或比较","AUC","95% 区间"],
              [(names[r["predictor"]],r["n"],r["used"],f'{float(r["auc"]):.3f}',
                f'{float(r["lo"]):.3f}–{float(r["hi"]):.3f}') for r in usage])+
        """<p>若只把实际采用计为阳性，用途分的 AUC 为 0.527。若把同篇前文所有能找到的引用合并，至少被采用或直接比较一次的有 37 篇，对应 AUC 为 0.591。两者的区间都包含 0.5。</p>
        <h2>同一项成果可以起不同作用</h2>
        <p><a href="https://arxiv.org/abs/2111.03606">第三版引力波瞬变目录</a>在样本内有 26 条明确引用。15 条只介绍背景，9 条实际采用，2 条直接比较。例如，一篇<a href="https://arxiv.org/pdf/2207.10870v1#page=1">振铃论文</a>用事件增加引出问题，另一篇<a href="https://arxiv.org/pdf/2408.16828v1#page=21">选择函数论文</a>直接调用目录中的后验样本。</p>
        <p>89 篇前文中，天文、高能和引力占 82 篇。后文可能共享数据与作者。没有找到明确标识符的论文不进入分母。这个检验不能给出一篇新论文将被使用的概率。</p>
        <p class="accent">评阅时写明哪项结果能用于哪一步计算或观测，复评时再核实用途是否实现。<a href="https://github.com/0923katouC/physics-paper-eval/blob/main/docs/usage.zh.md">查看分析</a>　<a href="https://github.com/0923katouC/physics-paper-eval/blob/main/results/usage.csv">逐条检查依据</a></p>"""))
    return pages


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    dest=p.parse_args().output
    body=''.join(first()+more())
    dest.write_text('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>'+title+
                    '</title><style>'+han_css(body)+CSS+'</style></head><body>'+body+
                    '</body></html>',encoding="utf8")

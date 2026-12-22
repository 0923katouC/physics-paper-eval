"""Assemble the pre-observation candidate without touching the two reference prompts."""
from paper_eval.catalog import ROOT, file_hash

FOLDER=ROOT/"prompts/paired"
OLD="886730ec736e9fa2d2ffbaee1915a9cf6afc1e31c0d46f0cb9d5878dd6db483a"
NEW="ba912af4a59122948d0096a4ca69be9547fc9b010ba713a79f658f3031635b6f"
ORIGINAL=FOLDER/"original-public.zh.txt"
PUBLISHED=ROOT/"prompts/physics-paper-eval-v2.1.txt"
ANCHOR=FOLDER/"evidence-anchors.zh.txt"


def replace_section(t,begin,end,material):
    head=t.index(begin)
    tail=t.index(end,head)
    return t[:head]+material.strip()+"\n\n"+t[tail:]


def build():
    t=(ROOT/"prompts/physics-review.zh.md").read_text(encoding="utf8")
    t=t.replace("跨领域校准版 v2","按物理证据分档的对照版")
    for a,b in [
        ("I1（20%）","I1（25%）"),("I3（60%）","I3（55%）"),
        ("I = 0.20×I1 + 0.10×I2 + 0.60×I3","I = 0.25×I1 + 0.10×I2 + 0.55×I3"),
        ("8%、4%、24%、4%","8.75%、3.50%、19.25%、3.50%"),
        ("有效权重等于 40%","有效权重等于 35%"),
        ("权重覆盖率为 90%，创新性内部覆盖率为 80%","权重覆盖率为 86.25%，创新性内部覆盖率为 75%"),
        ("(22×S + 4×I2 + 24×I3 + 4×I4 + 21×V + 13×D + 2×P) / 90",
         "(25×S + 3.5×I2 + 19.25×I3 + 3.5×I4 + 20×V + 13×D + 2×P) / 86.25"),
        ("至多贡献 2 分","至多贡献 5 分"),("0.22×S_pub","0.25×S_pub"),("0.40×I_pub","0.35×I_pub"),
        ("0.21×V_pub","0.20×V_pub"),("0.02×H_pub","0.05×H_pub"),
        ("先写出研究之前的两个可行解释、可测范围、计算能力或定理假设",
         "按任务说明研究前仍可行的解释、可测范围、计算能力或定理假设"),
        ("结尾再总结当前状态。","同一命题的判定在结尾无需重复。"),
    ]:
        t=t.replace(a,b)
    for code,src,dst in (("S",22,25),("I",40,35),("V",21,20),("H",2,5)):
        lines=t.splitlines(keepends=True)
        lines=[s.replace(f"| {src}% |",f"| {dst}% |") if s.startswith(f"| {code} ") else s for s in lines]
        t="".join(lines)
    t=replace_section(t,"### 6.5","## 七",(FOLDER/"anchors.zh.md").read_text(encoding="utf8"))
    t=replace_section(t,"### 8.1","H 的人工评分需要",(FOLDER/"uses.zh.md").read_text(encoding="utf8"))
    t=t.replace("## 十三 期刊定位与独立验证","""### 12.4 交付可核查的盲评记录

先写一条具体结果、一条影响适用范围的条件及材料位置。逐项记录 S、I2、I3、I4、V、D、P 的评分和理由。没有可定位的核心正文证据时，保留编号并弃评。不能把小幅改进推断成重大突破，不能把未取得的资料当成论文的错误。区分“需要进一步核查”和“已确认不成立”。对作者、题名或真实去向的辨认风险另行标记。

## 十三 期刊定位与独立验证""")
    t=t.replace("引用次数可以作为传播观察量，权重为零。","引用次数可以作为传播观察量，权重为零。追查后文实际采用了什么、比较了哪项前后结果、是否只是介绍背景。严格核对数据来源和作者重合。")
    return t.rstrip()+"\n"


def inputs(old_path):
    if file_hash(old_path)!=OLD:
        raise ValueError("Original v1 SHA-256 mismatch. The public version omits the personal paragraph.")
    if file_hash(PUBLISHED)!=NEW or ANCHOR.read_text(encoding="utf8")!=build():
        raise ValueError("Published or trial prompt differs")
    a=old_path.read_text(encoding="utf8").split("## 我的研究背景")
    b=ORIGINAL.read_text(encoding="utf8").split("## 我的研究背景")
    assert a[0]==b[0] and a[-1].split("## 文献输入")[-1]==b[-1].split("## 文献输入")[-1]
    return {"old":old_path,"new":PUBLISHED,"anchor":ANCHOR}


if __name__=="__main__":
    ANCHOR.write_text(build(),encoding="utf8")
    print(ANCHOR.name,file_hash(ANCHOR))

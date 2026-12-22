"""Build one portable UTF-8 prompt using the locked review text and fitted parameters."""
from collections import Counter
import json
from math import fsum
from string import Template

from paper_eval.catalog import CLASS, DATA, JOURNALS, RESULTS, ROOT, rows
from paper_eval.model import KNOWN, PAIRS, class_prob, rank

PROMPTS = ROOT / "prompts"
FILE = PROMPTS / "physics-paper-eval-v2.1.txt"


def parameters(model):
    raw = model["ll"]["raw"]
    adj = model["ll"]["norm"]
    base = class_prob(model["panel"]["base"])
    labels = {k: "、".join(j for j in CLASS if CLASS[j] == k) for k in KNOWN}

    def vals(d):
        return "、".join(f"{d[k]:.10g}" for k in KNOWN)

    return dict(
        **labels, rawmean=vals(raw["means"]), rawvar=f'{raw["variance"]:.10g}',
        rawbase=vals(base), normmean=vals(adj["means"]), normvar=f'{adj["variance"]:.10g}',
        shift="，".join(label + f'{-adj["offsets"][k]["offset"]:+.10f}' for k, label in
                       (("Astro", "天文（astro-ph.*）"), ("GR", "引力（gr-qc）"), ("HEP", "高能（hep-*）"))),
        rawrange=" 至 ".join(f"{x:.9f}" for x in raw["span"]),
        adjrange=" 至 ".join(f"{x:.9f}" for x in adj["span"]),
    )


def paired(model):
    hits = {r["pair"]: r for r in rows(RESULTS / "pairs.csv")}
    for a, b in PAIRS:
        key = a + "/" + b
        pair, stats = model["pairs"][key], hits[key]
        u, v = (pair["means"][j] for j in (a, b))
        yield (key, f"{(u+v)/2:.10f}", f"{(u-v)/pair['variance']:+.10f}",
               f"{pair['span'][0]:.6f}–{pair['span'][1]:.6f}",
               f"{pair['n'][a]}/{pair['n'][b]}", f"{stats['correct']}/{stats['n']}")


def historical(model):
    """A top-three overall candidate must be in its group's top three."""
    counts = Counter()
    for r in rows(DATA / "prior.csv"):
        counts[r["category"]] += int(r["n"])
    for cat, prior in sorted(model["population"]["by_category"].items()):
        def block(k):
            member = {j: prior[j] for j in JOURNALS if CLASS[j] == k}
            parts = [f"{fsum(member.values()):.10g}"]
            parts.extend(j + "=" + f"{member[j]:.10g}" for j in rank(member, 3))
            return " ".join(parts)
        yield (cat, str(counts[cat]), f"{prior['OTHER']:.10g}", *(block(k) for k in KNOWN))


def build():
    model = json.loads((RESULTS / "fit.json").read_text())
    core = (PROMPTS / "physics-review.zh.md").read_text(encoding="utf8")
    first, body = core.split("\n", 1)
    body = body.replace("才按第十三节给出定量结果", "才按第十三、十四节给出定量结果")
    body = body.replace("先写出研究之前的两个可行解释、可测范围、计算能力或定理假设",
                        "按任务说明研究前仍可行的解释、可测范围、计算能力或定理假设")
    body = body.replace("分别报告得到材料、实际评阅和达到评分条件的篇数。",
                        "分别报告取得材料、实际评阅和达到评分条件的篇数。")
    body = body.replace("结尾再总结当前状态。", "同一命题的判定在结尾无需重复。")
    body = body.replace("### 8.1 各项的共同尺度与等值实例", """对 V 保留一项可以回查的判断。写清下游任务、将使用的具体量或计算步骤、所需条件和相对旧办法能多完成什么。尚未发生的用途标作预测，已观察到的用途必须有来源。没有具体应用证据时，不把宏大的应用设想算作已经实现的用途。

### 8.1 各项的共同尺度与等值实例""")
    body = body.replace("引用次数可以作为传播观察量，权重为零。", """引用次数可以作为传播观察量，权重为零。

重评时逐项列出前文成果、后文正文位置、是否共用作者或数据、实际使用方式、作用范围和原判断是否需要改变。区分采用前文作为输入、直接对照前文的结果、仅在背景中提及以及无法判断。比较结果须写明支持、限制或冲突的具体内容。不能仅由引用推出支持，未找到引用也不能判定没有用途。""")
    caution = """
直接使用时，在“文献输入”中写明任务。单篇深评可直接附全文。需要严格盲测时，只把第十二节所需的评阅规则和匿名证据交给评分人，推荐单独使用仓库中的 prompts/blind.zh.md。独立保存评分后再把第十四节交给预测人。若在同一对话中操作，说明评分人见过预测规则，不能声称完成独立双盲。
"""
    ref = Template((PROMPTS / "reference.zh.in").read_text(encoding="utf8"))
    appendix = ref.substitute(**parameters(model),
        pairs="\n".join(" | ".join(r) for r in paired(model)),
        priors="\n".join(" | ".join(r) for r in historical(model)))
    return first + ".1\n" + caution + body.rstrip() + "\n\n" + appendix.rstrip() + "\n"


if __name__ == "__main__":
    text = build()
    FILE.write_text(text, encoding="utf8")
    print(FILE.name, len(text), "characters")

"""Regenerate the per-venue and per-primary-category atlas."""
from collections import Counter
from paper_eval.catalog import ROOT,DATA,RESULTS,rows,CATALOG,CLASS,JOURNALS


def main():
    a=list(rows(RESULTS/"distributions.csv"))
    by={(r["sample"],r["by"],r["group"]):r for r in a}
    frame=Counter()
    for r in rows(DATA/"frame_counts.csv"):
        frame[r["journal"]]+=int(r["n"])
    out=["# 首轮分刊与分领域结果","",
         "每一行的分位数来自 2024 年分层留出组的首版原分。训练列只计有分的文章。首选和前三按 34 刊中的具体刊名计，组别命中按 A 或 B 对 C 计。不同刊物的方向配额不同。读表时先看样本数，尤其不要依据四至六篇文章的中位数给期刊排名。","",
         "## 34 刊","",
         "抽样框列按封存的 2019–2024 年 DOI 规则计数。点击刊名可查看出版方说明。[全部分箱](../results/score_bins.csv)与[每个刊物和方向的交叉表](../results/distributions.csv)提供原始分母。","",
         "| 刊物 | 组别 | 范围 | 抽样框 | 训练 | 留出 | 25% | 中位数 | 75% | 组别命中 | 首选 | 前三 |",
         "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for j in sorted(JOURNALS,key=lambda j:(CLASS[j],j)):
        info=CATALOG[j]
        tr,te=[by[key,"journal",j] for key in ("train","test")]
        out.append(f'| [{j}]({info["source"]}) | {CLASS[j]} | {info["scope"]} | {frame[j]:,} | {tr["n"]} | {te["n"]} | '
                   f'{float(te["q25"]):.1f} | {float(te["median"]):.1f} | {float(te["q75"]):.1f} | {te["tier_ok"]} | {te["top1"]} | {te["top3"]} |')
    out+=["","## 细分主分类和任务","",
          "AUC 使用原分比较 A 或 B 对 C。空白表示只有一类或没有足够样本，无法排序比较。主分类取元数据快照的第一项，交叉分类不重复计篇。单格低于 10 篇时只把数值看作个案描述。",""]
    for gran in ["category","task"]:
        label={"category":"arXiv 主分类","task":"研究任务"}[gran]
        out.extend([f"| {label} | 训练 | 留出 | 中位数 | AUC | 组别命中 | 首选 | 前三 |","|---|---:|---:|---:|---:|---:|---:|---:|"])
        for te in [r for r in a if r["sample"]=="test" and r["by"]==gran]:
            j=te["group"]
            tr=by.get(("train",gran,j),{"n":0})
            auc=f'{float(te["score_auc"]):.3f}' if te["score_auc"] else " "
            out.append(f'| {j} | {tr["n"]} | {te["n"]} | {float(te["median"]):.1f} | {auc} | {te["tier_ok"]} | {te["top1"]} | {te["top3"]} |')
        out.append("")
    (ROOT/"docs/atlas.zh.md").write_text("\n".join(out),encoding="utf8")


if __name__=="__main__":
    main()

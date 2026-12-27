# 物理成果分级版的复算和使用

本项只使用 720 篇首版。2020 年的 240 篇是原主组的校准材料，分别重新评阅。另 480 篇取自 2022 年，排除了之前的 1,289 篇和初次配对试验的 936 篇。新读者请先看[预设方案](levels-protocol.zh.md)和[完整提示词](../prompts/paired/physical-levels.zh.txt)。

本轮中断时原版、v2.1 和分级版分别完成 96、104 和 368 条。恢复前按相同快照和首版文件重建材料，验证每个编号、页码、提示词和输入指纹。续评使用相互隔离的新上下文，从首个空行开始。可用 [v2.3 重放步骤](venue-reproduce.zh.md)核对初次提交的前缀。另见[单列文字勘误](../data/levels/errata.csv)。

## 复算公开结果

沿用[主检验复算说明](paired-reproduce.zh.md)的临时目录和 Python 环境。所有命令从独立副本的根目录运行。前几步只需要公开的表格，不下载论文。

```sh
python -m levels.lock verify
python -m levels.lock replay
python -m levels.analyze
python -m levels.figures
python -m levels.verify
python -m paired.tables
python -m paired.interactive
diff -qr "$repo/results/levels" results/levels
cmp "$repo/docs/paired-tables.zh.md" docs/paired-tables.zh.md
cmp "$repo/paired-comparison.html" paired-comparison.html
```

检查程序把公开的[评分表](../data/levels/ratings.csv)还原为三份原始工作表，比较逐字节校验值。再从七项重算原分，复核留出文章不与历史数据重叠，并用 scikit-learn 独立复算准确率、对数损失和各主分类 AUC。若对照模型求解器、Python 版本和机器不同，浮点末位可能有别。请保留原封存文件并另行比较差异。

## 将一篇论文代入

```sh
python -m levels.predict level 4 4 5 3 4 5 5
python -m levels.predict old 75 75 90 60 75 90 90
```

两行都是人为设定的算例。参数顺序始终为 S、I2、I3、I4、V、D、P。第一行要求按分级版提交 0 至 6 的等级，程序再查固定表。第二行把相同的分值作为原版的百分制输入。两者原始初评分相同，但两版实际采用不同的评阅说明、各自的校准曲线，不宜套用另一个版本的期刊阈值。

| 等级 | 计入公式的分数 | 对知识或能力增量 I3 的含义 |
|---:|---:|---|
| 0 | 0 | 声称的新增内容均被明确否定，且无独立成果 |
| 1 | 25 | 只完成准备，关键步骤没有建立 |
| 2 | 45 | 可确认只换例或重述，独立增量很小 |
| 3 | 60 | 具体可用的局部补充 |
| 4 | 75 | 可独立使用的条件性结果或能力 |
| 5 | 90 | 关键判断、可行解释或能力发生定性变化 |
| 6 | 100 | 决定性事实、普遍命题的反例或开辟全新的一类检验 |

其他分项分别依第 6.5 与 8.1 节自己的定义选择等级。材料不足时不填零分。匿名初读不评 I1、H。将七项记为转换后的百分数，分级版沿用原版的初评计算式。

$$
q=\frac{25S+3.5 I_2+19.25 I_3+3.5 I_4+20 V+13D+2P}{86.25}.
$$

## 重建资料

需先在临时副本按[主试验第 4 节](paired-reproduce.zh.md)取得原始抽样框和首版 PDF。相同 240 篇直接复制到临时数据目录，程序逐个比对 PDF 与去标识材料底稿的指纹。分发前另按[匿名化补查](paired-masking.zh.md)移除 1 份校准和 8 份检验材料中残留的身份信息。正式材料只在临时目录保存。

```sh
python -m levels.design draw --work "$work/levels" --original "$work/paired" --frame "$work/real/eligible.csv"
python -m levels.design reuse --work "$work/levels" --original "$work/paired"
python -m scripts.fetch "$work/levels" --jobs 3
python -m levels.packets index --work "$work/levels" --archive "$work/arxiv317.zip"
python -m levels.packets build --work "$work/levels" --pack "$work/level-packets"
cmp "$repo/data/levels/packets.csv" data/levels/packets.csv
```

有原始附件时可以运行 `python -m levels.packets assign`，同时传入 `--pack`、`--readers` 和 `--old`。要重新评阅，必须遮蔽正式期刊和原始评分，各版分开。在历史文件已公开的条件下，严格复验应另选新样本，单独保存脚本、输入和各阶段记录。

[原始工作表登记](../data/levels/review.json)、[校准文章](../data/levels/training.csv)、[查询](../data/levels/queries.csv)、[概率向量](../results/levels/predictions.json)、[封存清单](../results/levels/lock.json)与[揭晓标签](../data/levels/outcomes.csv)分开存放。校准标签开放之后，`levels.lock predict` 不读取 2022 年真实刊名。`levels.lock reveal` 核对预测散列后才导出标签。`levels.audit` 复用 2020 年的登记核对结果，另核对 2022 年的 DOI 与期刊。外部登记会变化，复算发布的指标应复用公布的[登记表](../data/levels/registration.csv)。

## 主要统计表

| 输出 | 统计口径 |
|---|---|
| [逐篇结果](../results/levels/papers.csv) | 每篇一行，含七个等级、转换后的分项和前两个版本的百分制分项。 |
| [总体与领域](../results/levels/metrics.csv) | old_level 为原版和分级版共同可评，common 为三版共同可评。all 对弃评取 0.5。 |
| [配对差值](../results/levels/contrasts.csv) | 以 arm 减 reference 为方向，保留配对的 95% 区间与两类误判转换。 |
| [判据](../results/levels/criteria.csv) | 按预先设定的分差、实际预测收益和性能容忍度分开记录，1 表示达到。 |
| [集中程度](../results/levels/concentration.csv) | 论文、各刊中位数、至少 8 篇的刊物中位数三个口径。 |
| [平分记录](../results/levels/ties.csv) | 同分类内跨两组的可比论文对数、较高、相等、较低。多对之间共享论文。 |
| [逐刊比较](../results/levels/journal_pairs.csv) | 只比较两刊均有论文的主分类，按同分类内论文对数加权。 |
| [每个项目](../results/levels/components.csv) | 两组分项均值、差值、分散程度和唯一取值个数。 |

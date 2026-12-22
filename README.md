# Physics Paper Eval · 物理与天文论文评价

**当前推荐 v2.2**，恢复原学术权重，保留 v2.1 对 15 类物理与天文问题的细化。发表时贡献、当前价值、可信度和核心命题状态分别报告。

[**下载最终版提示词**](https://raw.githubusercontent.com/0923katouC/physics-paper-eval/main/prompts/physics-paper-eval-v2.2.txt) · [**两轮盲测与分领域表**](docs/paired-results.zh.md) · [分项权重](docs/weights.zh.md) · [版本下载](https://github.com/0923katouC/physics-paper-eval/releases)

## 80 分能区分哪些期刊？

在 2023 年首评中，原版给 PRL、PRD、JHEP 和 JCAP 的初评分中位数分别为 **84.2、80.5、80.7 和 81.2**。四刊的分数区间有重叠。同为 80 分的论文，仍要结合研究问题、证据和读者群判断去向。

![八本物理与天文期刊的首评和独立重评分布，比较原版、v2.1 与证据分档版](docs/figures/paired-journals.svg)

左图为首评，右图为独立重评。圆点表示中位数，横线表示第 25 至 75 百分位，括号内为论文篇数。每轮均取三版共同有分的 478 篇主组论文，图中选取其中八刊。**证据分档版是实验对照，v2.2 未单独盲测。**

<details>
<summary>展开全部 34 刊的分数分布</summary>

![34 本期刊按原版首评中位数排列，两轮共用相同横轴](docs/figures/paired-all-journals.svg)

按原版首评中位数排列，便于对照同一本刊在两轮中的位置。部分刊物只有两至四篇，样本中位数不能当作期刊排名。

</details>

## 使用最终版

单篇评价时，将[完整提示词](prompts/physics-paper-eval-v2.2.txt)与论文一起提交，写明受评版本和问题。严格盲评时仅提交[匿名初读规则](prompts/blind-v2.2.zh.md)和去标识的首版材料，先保存评分与依据，再讨论期刊。

| 评分项 | 问题重要性 S | 创新性 I | 成果用途 V | 设计 D | 同期需求 H | 清晰度 P |
|---|---:|---:|---:|---:|---:|---:|
| v2.2 | 25% | 35% | 20% | 13% | 5% | 2% |

创新性内部的前序差异、跨过的障碍、知识增量和成立范围分别为 25%、10%、55%、10%。匿名初读不计 I1、H，权重覆盖率 86.25%。[机读权重](paper_eval/rubric.json)使用 `v1`。三表输入示例为 `python -m paper_eval score examples/v2.2.json`。

## 两轮同篇盲测

两轮各用三个独立的 Codex 上下文评阅同一批 936 篇文章。下表只比较原版与 v2.1 均可评分的 2023 年主组论文。在每个主分类中，A 或 B 组与 C 组原定各占一半。A 组为 Nature 和 Science，B 组含 PRL、PRX 和 ApJL 等，C 组含 PRD、JHEP、JCAP 和 ApJ 等。[完整分组](data/journals.tsv)按编辑定位预设。两轮共享论文。

| 轮次 | 原版命中 | v2.1 命中 | 原版对数损失 | v2.1 对数损失 |
|---|---:|---:|---:|---:|
| 首评 | 336/478 | 336/478 | 0.57592 | 0.58596 |
| 独立重评 | 335/479 | 337/479 | 0.58571 | 0.58290 |

两轮中完整版本的概率损失差方向相反，95% 区间均含零。单独换成 v2.1 权重，两轮损失均略增。v2.2 据此恢复原权重，本次合并后的提示词未单独重测。2022 年固定等级试验未完成，不计入结论。

### 12 个方向的期刊定位命中率

两轮中，原版在核物理方向分别判对 31/40 和 33/40，在宇宙学方向分别判对 22/39 和 21/39。下图比较三版都能评分的论文，每轮共 478 篇，括号为各方向的分母。上表只要求两版有分，重评因此多一篇。

![十二个研究方向中三种提示词的两组期刊定位命中率，左为首评，右为独立重评](docs/figures/paired-field-hits.svg)

<details>
<summary>展开各方向的组间分差</summary>

![各方向 A 或 B 组与 C 组初评分中位数之差](docs/figures/paired-field-gaps.svg)

分差等于 A 或 B 组的中位数减去 C 组的中位数。分差变大时，仍需结合上图的命中率判断是否减少了误判。

</details>

[12 个方向对照](results/paired/fields.csv) · [首评逐篇表](results/paired/first-reading.csv) · [重评逐篇表](results/paired/second-reading.csv) · [预设方案](docs/paired-protocol.zh.md) · [统计与分解公式](docs/paired-principles.zh.md)

## v2.1 历史实验与工具

以下 1,289 篇研究、34 刊预测和旧计算器按发布时权重封存。旧计算器的评分与预测都沿用 v2.1 权重，使用 v2.2 时请按最终版第十四节选择历史参照，避免直接套用旧阈值。

[历史提示词](prompts/physics-paper-eval-v2.1.txt) · [原测试报告](docs/report.zh.pdf) · [v2.1 离线计算器](https://raw.githubusercontent.com/0923katouC/physics-paper-eval/main/calculator.html) · [历史逐篇记录](results/all_papers.csv)

### v2.1 的三轮历史测试

首轮训练组取自 2021–2022 年，338 篇中 335 篇有分。首轮留出、开放抽样和后两轮共 951 篇，949 篇有分。三轮合计取得 **1,289 份互异的首版 PDF，1,284 篇达到初评条件**。年份按 arXiv 首版编号划分。54,404 篇早期摘要用于训练主题模型，单独计数。

| 问题与样本 | 参照 | 结果 |
|---|---|---|
| 2024 年，34 刊分层组，两组定位 | 只看主分类 213/323（65.9%） | 只看分数 252/323（78.0%），方向加比较分 **261/323（80.8%）** |
| 同一批论文，更细的定位 | 三组判对 242/323（74.9%） | 具体刊名首选 87/323（26.9%），前三 181/323 |
| 2024 年，开放抽样 | 120 篇含 3 篇会议文章。117 篇期刊文章中 59 篇在名单内 | 具体刊名首选 **22/117（18.8%）**，前三 45/117。名单外均计为未命中 |
| 2025 年，同一主分类四刊等额 | 只看分数 99/304 | 直接合并主题后首选 109/304，但概率损失变差。揭晓后用这批数据校准 |
| 2026 年上半年，新的同方向四刊样本 | 204 篇中 1 篇弃评。只看分数 60/203（29.6%），直接合并 73/203（36.0%） | 校准后首选 **82/203（40.4%）**，平均对数损失从 1.4055 降至 1.2462 |

![2024 年分层留出组的初评分累积分布与两组定位概率的校准情况](results/figures/diagnostics.svg)

左图为各组初评分的累积分布。右图对照模型概率与实际比例，斜线表示两者相等，误差线为 95% Wilson 区间。开放组只画已确认在 34 刊内的 59 篇。[分箱数据](results/verified_bins.csv)

期刊组别按本项目的编辑定位假设预设。A 组为 Nature、Science。B 组为 PRL、PRX、Nature Physics、Nature Astronomy、ApJL、PRX Quantum、Nature Communications、Science Advances。C 组为其余 24 刊，包括 PRD、JHEP、JCAP、ApJ、A&A 与 MNRAS。两组判别比较 A 或 B 和 C。A 组单独只判对 4/20。各组均有高价值论文，分组不代表官方分区。

**同一层的刊名往往要靠研究问题区分。** 2026 年限定 JHEP 和 JCAP，分数模型判对 18/41，结合主题并校准后判对 30/41。限定 PRL 与 PRD，校准后判对 30/42，比只按分数少一篇。这些都是四刊概率进一步限定到两刊的结果。

[首轮详细结果与置信区间](docs/results.zh.md) · [后两轮的主题与校准检验](docs/forecast.zh.md) · [物理命题追踪](docs/evidence.zh.md) · [五组历史检验](docs/outcomes.zh.md)

## 评分能否预测成果的用途

在三轮样本中，另按明确的 arXiv 编号或 DOI 找到 158 对相隔至少 90 天的论文。每篇前文预选一条引用后，有 22 篇实际使用、7 篇直接检验、60 篇只作背景。**前文用途分区分前两类和背景的 AUC 为 0.572（95% 区间 0.450–0.692）**，区间包含随机排序的 0.5。这个结果不足以支持把高分当成今后会被采用的保证。

[追加检验方案](docs/usage-protocol.zh.md) · [分析与物理实例](docs/usage.zh.md) · [158 对引用及正文页码](results/usage.csv)

## 如何复算 v2.1 历史实验

在仓库根目录用 Python 3.11 或更高版本运行。下列算例及封存检查仅依赖标准库。

```sh
python -m paper_eval score examples/example.json
python -m paper_eval predict gr-qc 80 80 80 80 80 80 80 --pair PRL/PRD
python -m scripts.validate verify
```

七项顺序为 S、I2、I3、I4、V、D、P。需要重放全部概率、复建抽样框、训练主题模型或检验浏览器时，参阅[复算、数据字典与重评说明](docs/reproduce.zh.md)。

## 协议与揭晓顺序

每轮先保存评阅、代码和预测，再打开待测论文的真实去向。链接指向对应的 Git 提交，封存文件列出 SHA-256 校验值。版本历史可核查文件顺序。本研究由同一名 AI 回顾性评阅，可能存在内容识别、期刊线索、选段偏差与发表时间偏差。

| 实验 | 设计与抽样 | 评分 | 预测 | 揭晓 |
|---|---|---|---|---|
| 2024 | [预设协议](docs/protocol.zh.md) · [抽样](https://github.com/0923katouC/physics-paper-eval/commit/5f9292a) · [揭晓前追加检验](docs/addendum.zh.md) | [781 篇](https://github.com/0923katouC/physics-paper-eval/commit/adb5f98) | [443 个向量](https://github.com/0923katouC/physics-paper-eval/commit/0e7cb60) | [原始标签](https://github.com/0923katouC/physics-paper-eval/commit/f4e581a) · [出版登记核对](results/registration_changes.csv) |
| 2025 | [四刊协议](docs/matched-protocol.zh.md) · [抽样](https://github.com/0923katouC/physics-paper-eval/commit/955534b) | [304 篇](https://github.com/0923katouC/physics-paper-eval/commit/011e92d) | [原联合模型](https://github.com/0923katouC/physics-paper-eval/commit/7d3453c) | [标签](https://github.com/0923katouC/physics-paper-eval/commit/54601c7) |
| 2026 | [校准协议](docs/calibration-protocol.zh.md) · [抽样](https://github.com/0923katouC/physics-paper-eval/commit/d11975c) | [204 篇](https://github.com/0923katouC/physics-paper-eval/commit/4a54461) | [校准前后](https://github.com/0923katouC/physics-paper-eval/commit/e651383) | [标签](https://github.com/0923katouC/physics-paper-eval/commit/c1dfbe7) |

## 数据和使用范围

[34 刊目录](data/journals.tsv)涵盖 APS 系列、JHEP、JCAP、天文主流刊及跨学科刊。[NASA ADS 目录](https://adsabs.harvard.edu/abs_doc/journals1.html)用于[核对期刊代码](data/ads_directory.csv)，ApJ 和 ApJL 共用代码。文章来自 [Cornell arXiv 第 317 版快照](https://www.kaggle.com/datasets/Cornell-University/arxiv/versions/317)及对应首版 PDF。逐篇以 [Crossref 登记](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)和出版方资料核对发表载体，未逐篇调用 ADS API。

本项目估计的是已发表样本中的去向，未收集投稿与拒稿记录，不能解释为录用率。物理价值以可定位的知识增量、适用范围和后续独立证据为依据。目前有命题案例、后文用途核查与传播指标，尚无经过验证的物理价值真值标签。

仓库原创代码、提示词、文档及自制结果按 [MIT](LICENSE) 开放。arXiv 快照元数据采用 CC0。第三方论文、期刊资料及字体保留各自许可。仓库不分发论文全文。

**English.** A Chinese-language research rubric and reproducible benchmark for physics and astronomy. The evaluation separates scientific contribution, present-day value, reliability and publication venue. The offline calculator runs locally. See the [methods](docs/protocol.zh.md), [results](docs/results.zh.md) and [time-split validation](docs/forecast.zh.md).

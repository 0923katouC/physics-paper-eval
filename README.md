# Physics Paper Eval · 物理与天文论文评价

将一篇论文的**物理贡献、命题可靠性与期刊去向**分别评价。v2.3 保留原学术权重和 15 类物理核查标准，新增按研究方向校准的概率计算、匿名评阅记录、预测封存和错例复查。累计测试 **2,705 篇去重论文**，目录覆盖 APS 系列、JHEP、JCAP 和主流天文期刊等 34 刊。

[**下载 v2.3 提示词**](https://raw.githubusercontent.com/0923katouC/physics-paper-eval/main/prompts/physics-paper-eval-v2.3.txt) · [**离线计算器**](https://github.com/0923katouC/physics-paper-eval/releases/download/v2.3.0/venue-calculator.html) · [**20 页报告**](docs/paired-report.zh.pdf) · [**完整使用包**](https://github.com/0923katouC/physics-paper-eval/releases/download/v2.3.0/physics-paper-eval-v2.3.0.zip) · [单篇操作](docs/workflow.zh.md)

## 这次提高了多少

同一批 2022 年首版论文中，480 篇有 479 篇可评。给定真实研究主分类，模型先判断 A 或 B 组与 C 组，再在该分类的 2 至 9 本候选刊内选首刊。A 或 B 包括 Nature、Science、PRL、PRX、ApJL 等，C 包括 PRD、JHEP、JCAP、ApJ 等。两侧在每个主分类各占一半。

| 模型 | 分组命中 | 同分类 AUC | 分组对数损失 | 首选刊名命中 |
|---|---:|---:|---:|---:|
| 只看期刊配额 | 240/479（50.1%） | 0.500 | 0.6931 | 176/479（36.7%） |
| 只用 v2.2 总分 | 333/479（69.5%） | 0.769 | 0.5865 | 197/479（41.1%） |
| 分项与领域校准 | 350/479（73.1%） | 0.811 | 0.5489 | 208/479（43.4%） |
| **分项、领域与主题** | **359/479（74.9%）** | **0.823** | **0.5171** | **222/479（46.3%）** |

联合模型比总分基准多判对 **26 篇分组、25 篇首选刊名**。分组净增 5.43 个百分点，配对 95% 区间为 +2.09 至 +8.56。首选刊名净增 5.22 个百分点，区间为 +1.67 至 +8.56。AUC 衡量同一主分类内的排序，越高越好。对数损失衡量预测概率的误差，越低越好。

![十二方向总分基准与联合模型在期刊分组和首选刊名上的命中率与配对重抽区间](docs/figures/venue-fields.svg)

蓝色为总分基准，紫色为联合模型。左图判断组别，右图判断具体刊名。宇宙学、粒子实验与格点各多判对 6 篇分组。引力与相对论少判对 2 篇，高能天体物理、量子信息与基础、原子光学与应用各少判对 1 篇。

[主检验和误判](docs/venue-results.zh.md) · [12 方向、26 主分类与 34 刊明细](docs/venue-tables.zh.md) · [原始预测](results/venue/predictions.json) · [逐篇证据](results/venue/papers.csv) · [模型与归一化](docs/venue-model.zh.md) · [复算](docs/venue-reproduce.zh.md)

## 学术初评分只有 80 分，能判断期刊吗？

![八刊在完整 v2.2、固定等级和联合模型定位读数上的中位数和四分位范围](docs/figures/venue-separation.svg)

左图是初评分 $q$，中图是独立评阅者按固定等级给出的原分，右图是联合模型的期刊定位读数 $J$。每行圆点为中位数，横线为四分位范围。

- 完整 v2.2 的两组初评分中位数相差 **4.67 分**。在另一项原版对照里，逐项先判等级把分差从 5.18 拉到 9.91 分，同分类 AUC 却从 0.769 降至 0.730。固定等级保留为实验选项。
- 令 $J$ 等于论文属于 A 或 B 组的条件概率乘以 100。两组 $J$ 中位数相差 **41.29 点**。这个差距反映对期刊去向的判断，学术权重与物理分不变。
- 在 gr-qc 的五本候选刊中，七项均为 80 时，分项校准给 PRL 47.46%、PRD 26.27%。若已知只在这两刊发表，按两刊概率之和重新归一，PRL 占 64.37%。[四篇接近 80 分的实际错例](docs/venue-results.zh.md)说明了单篇判断的风险。

<details>
<summary>只在把握较大时判断，能覆盖多少论文？</summary>

![两组预测的概率可靠性与不同门槛下的作答覆盖率](docs/figures/venue-reliability.svg)

置信度达到 80% 时，联合模型对 181 篇作答，判对 160 篇，命中率 88.4%，覆盖率 **37.8%**。其余 298 篇留作复核。不要把这项选择性命中率当作全样本表现。[五个门槛与区间](results/venue/selective.csv)

</details>

## 如何使用

1. **评价论文**。将[工作流提示词](prompts/physics-paper-eval-v2.3.txt)与论文一起提交，注明受评版本与知识截止日。分别记录发表时学术质量、当前学术质量、可信度和核心命题状态。
2. **盲评与定位**。先用[去标识材料](docs/workflow.zh.md)独立评阅，封存七项与证据，再打开离线工具。没有主题材料时使用分项校准，另有匿名英文正文时可加入主题。工具支持按领域、期刊和改对或改错的记录查阅原文页码。
3. **核验实际物理价值**。用[命题核查表](prompts/claim-check.zh.md)追踪前序、复现、限制与反例。可参考[八个单位和计算口径案例](docs/venue-physics.zh.md)、[三项物理推导复核](docs/paired-physics.zh.md)和[158 对后续使用记录](docs/usage.zh.md)。

| 学术评分项 | 问题重要性 S | 创新性 I | 成果用途 V | 设计 D | 同期需求 H | 清晰度 P |
|---|---:|---:|---:|---:|---:|---:|
| 原版、v2.2、v2.3 | 25% | 35% | 20% | 13% | 5% | 2% |

创新性内的前序差异、障碍、知识增量和成立范围分别占 25%、10%、55%、10%。匿名初读不计 I1、H，权重覆盖率 86.25%。[权重与分项依据](docs/weights.zh.md) · [机读权重](paper_eval/rubric.json) · [校准参数](results/venue/model.json)

本轮完整盲评实际使用[封存的 v2.2](prompts/physics-paper-eval-v2.2.txt)。v2.3 沿用第一至十三节，在第十四节加入已检验的两种评分模型换算式。联合预测还需要离线工具中的历史主题词表。新增排版与使用说明没有另行盲测。

```sh
python -m pip install -r requirements.txt
python -m venue predict gr-qc 80 80 80 80 80 80 80 --pair PRL/PRD
python -m paper_eval score examples/v2.2.json
python -m venue.verify
```

## 测试与揭晓顺序

新试验在 2020 年的 240 篇材料上校准，用 480 篇未参与过先前试验的 2022 年论文检验。2019 和 2021 年的 46,998 篇摘要只用于训练词表，未计入评阅篇数。此前中断的 568 条原始评阅逐字节保留。四个版本均完成 720 篇，先保存原始判断、模型和预测，最后核对真实期刊。

[试验方案](docs/venue-protocol.zh.md) → [前三版评分](https://github.com/0923katouC/physics-paper-eval/commit/4af5a13) → [完整 v2.2 评分](https://github.com/0923katouC/physics-paper-eval/commit/f52d3ce) → [预测封存](https://github.com/0923katouC/physics-paper-eval/commit/5c01843) → [揭晓标签](https://github.com/0923katouC/physics-paper-eval/commit/b01af03) → [出版登记复核](data/levels/registration.csv)

## 2023 年两轮同篇盲测

[两轮结论](docs/paired-results.zh.md) · [三版及分级版详表](docs/paired-tables.zh.md) · [离线对照工具](https://github.com/0923katouC/physics-paper-eval/releases/download/v2.3.0/paired-comparison.html)

![八刊两次独立评阅的原分分布](docs/figures/paired-journals.svg)

首评和独立重评各自采用同批 936 篇论文，每个版本使用单独的 Codex 上下文。下表比较原版与 v2.1 都可评分的 2023 年主组论文。两个轮次共享文章。

| 轮次 | 原版命中 | v2.1 命中 | 原版对数损失 | v2.1 对数损失 |
|---|---:|---:|---:|---:|
| 首评 | 336/478 | 336/478 | 0.57592 | 0.58596 |
| 独立重评 | 335/479 | 337/479 | 0.58571 | 0.58290 |

两轮中完整版本的概率损失差方向相反，95% 区间均含零。单独换成 v2.1 权重，两轮损失均略增。v2.2 据此恢复原权重。完整 v2.2 与固定等级版均在上文的独立样本上接受检验。

<details>
<summary>展开旧两轮的领域对比和 34 刊原分分布</summary>

![旧两轮的 34 刊分布](docs/figures/paired-all-journals.svg)

### 12 个方向的期刊定位命中率

两轮中，原版在核物理方向分别判对 31/40 和 33/40，在宇宙学方向分别判对 22/39 和 21/39。下图比较三版都能评分的论文，每轮共 478 篇，括号为各方向的分母。上表只要求两版有分，重评因此多一篇。

![十二个研究方向中三种提示词的两组期刊定位命中率，左为首评，右为独立重评](docs/figures/paired-field-hits.svg)

<details>
<summary>展开各方向的组间分差</summary>

![各方向 A 或 B 组与 C 组初评分中位数之差](docs/figures/paired-field-gaps.svg)

分差等于 A 或 B 组的中位数减去 C 组的中位数。分差变大时，仍需结合上图的命中率判断是否减少了误判。

</details>

[12 个方向对照](results/paired/fields.csv) · [首评逐篇表](results/paired/first-reading.csv) · [重评逐篇表](results/paired/second-reading.csv) · [预设方案](docs/paired-protocol.zh.md) · [统计与分解公式](docs/paired-principles.zh.md)

</details>

## v2.1 历史实验与工具

以下 1,289 篇研究、34 刊预测和旧计算器按发布时权重封存。旧计算器的评分与预测都沿用 v2.1 权重，使用新版时请按 v2.3 第十四节的校准参数与候选集试算。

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

## 历史协议与揭晓顺序

每轮先保存评阅、代码和预测，再打开待测论文的真实去向。链接指向对应的 Git 提交，封存文件列出 SHA-256 校验值。版本历史可核查文件顺序。此前三轮使用 AI 回顾性评阅，可能存在内容识别、期刊线索、选段偏差与发表时间偏差。

| 实验 | 设计与抽样 | 评分 | 预测 | 揭晓 |
|---|---|---|---|---|
| 2024 | [预设协议](docs/protocol.zh.md) · [抽样](https://github.com/0923katouC/physics-paper-eval/commit/5f9292a) · [揭晓前追加检验](docs/addendum.zh.md) | [781 篇](https://github.com/0923katouC/physics-paper-eval/commit/adb5f98) | [443 个向量](https://github.com/0923katouC/physics-paper-eval/commit/0e7cb60) | [原始标签](https://github.com/0923katouC/physics-paper-eval/commit/f4e581a) · [出版登记核对](results/registration_changes.csv) |
| 2025 | [四刊协议](docs/matched-protocol.zh.md) · [抽样](https://github.com/0923katouC/physics-paper-eval/commit/955534b) | [304 篇](https://github.com/0923katouC/physics-paper-eval/commit/011e92d) | [原联合模型](https://github.com/0923katouC/physics-paper-eval/commit/7d3453c) | [标签](https://github.com/0923katouC/physics-paper-eval/commit/54601c7) |
| 2026 | [校准协议](docs/calibration-protocol.zh.md) · [抽样](https://github.com/0923katouC/physics-paper-eval/commit/d11975c) | [204 篇](https://github.com/0923katouC/physics-paper-eval/commit/4a54461) | [校准前后](https://github.com/0923katouC/physics-paper-eval/commit/e651383) | [标签](https://github.com/0923katouC/physics-paper-eval/commit/c1dfbe7) |

## 数据和使用范围

[34 刊目录](data/journals.tsv)涵盖 APS 系列、JHEP、JCAP、天文主流刊及跨学科刊。[NASA ADS 目录](https://adsabs.harvard.edu/abs_doc/journals1.html)用于[核对期刊代码](data/ads_directory.csv)，ApJ 和 ApJL 共用代码。文章来自 [Cornell arXiv 第 317 版快照](https://www.kaggle.com/datasets/Cornell-University/arxiv/versions/317)及对应首版 PDF。逐篇以 [Crossref 登记](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)和出版方资料核对发表载体，未逐篇调用 ADS API。

2022 年新增 480 篇的期刊记录全部与登记吻合。目录共 34 刊，每个方向的候选组合和配额不同。各评阅上下文同属一个模型家族，可能存在记忆和识别偏差。本项目估计的是已发表样本中的去向，未收集投稿与拒稿记录，不能解释为录用率。物理价值以可定位的知识增量、适用范围和后续独立证据为依据。目前有命题案例、后文用途核查与传播指标，尚无经过验证的物理价值真值标签。

仓库原创代码、提示词、文档及自制结果按 [MIT](LICENSE) 开放。arXiv 快照元数据采用 CC0。第三方论文、期刊资料及字体保留各自许可。仓库不分发论文全文。

**English.** Physics Paper Eval separates scientific contribution, reliability and publication venue. The new benchmark uses 480 held-out papers across 26 subject categories and 34 journals. On 479 scorable papers, group accuracy rose from 69.5% to 74.9% and first-choice venue accuracy from 41.1% to 46.3%. The estimates are conditional on a balanced published sample. [Protocol](docs/venue-protocol.zh.md) · [Reproduction](docs/venue-reproduce.zh.md) · [Release](https://github.com/0923katouC/physics-paper-eval/releases/tag/v2.3.0)

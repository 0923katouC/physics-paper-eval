# 重放 v2.3 的预测与检查

本项目分开保存原始评阅、预测、标签与文字勘误。重放现有评阅的计算结果可以完全离线。重建英文片段和训练词表需要另备原始文件。重新独立评阅会产生新的判断，不能要求重新生成原有的分项。

## 1　只用公开文件

在本机非同步目录克隆仓库，用[复算环境](paired-reproduce.zh.md)建立独立临时副本和 Python 环境。保留 Python 断言检查，不要使用 `-O`。设置 `repo` 为只读源仓库，`work` 为独立临时目录。以下命令均在 `"$work/source"` 项目根目录运行。

```sh
python -m unittest discover -s tests -q
python -m paired.verify --replay
python -m levels.verify
python -m venue.material verify
python -m venue.freeze replay
python -m venue.evaluate
python -m venue.pairs
python -m venue.verify
python -m venue.tables
python -m venue.figures
python -m venue.prompt
python -m venue.web
diff -qr "$repo/results/venue" results/venue
cmp "$repo/prompts/physics-paper-eval-v2.3.txt" prompts/physics-paper-eval-v2.3.txt
cmp "$repo/venue-calculator.html" venue-calculator.html
cmp "$repo/docs/venue-tables.zh.md" docs/venue-tables.zh.md
python -m venue.kit "$work/physics-paper-eval-v2.3.0.zip"
```

`levels.verify` 从三份工作表复算原始等级、加权和与校准模型，核对入样记录。`venue.material verify` 还原完整 v2.2 的 720 行 JSONL，并逐字节验证中断前的 568 行。`venue.freeze replay` 只读校准和无标签查询，在临时目录重拟合，逐文件比对模型、预测和摘要。`venue.evaluate` 在校验预测锁后读入真实标签。`venue.verify` 独立用 NumPy 和 scikit-learn 核对加权、样本分母、概率归一性、排序、概率损失、选择性命中和配对差值。

字节级重放以最初的依赖版本为准。数学库差异可能改变浮点末位。请另行报告差异，不要覆盖已发布的锁文件。文件散列只能校验内容一致性，揭晓顺序还须核对 Git 提交历史。

## 2　重建词表与匿名证据

沿用[固定元数据快照](../data/frame.json)和[首版匿名材料步骤](levels-reproduce.zh.md)。所有下载、解压、匿名证据和浏览器预览均应保存在独立临时目录。在前述步骤中记作 `"$work/real/eligible.csv"` 的抽样框需与原 SHA-256 相同。

```sh
python -m venue.text extract "$work/history" --archive "$work/arxiv317.zip" --frame "$work/real/eligible.csv"
python -m venue.text train "$work/history"
python -m venue.material assign "$work/check-v22" --pack "$work/level-packets"
python -m venue.text packets "$work/level-packets"
python -m venue.verify --pack "$work/level-packets" --vectors "$work/parity.json"
node venue/test_tool.cjs venue-calculator.html "$work/ui" "$work/parity.json"
```

前两步只选 2019、2021 年历史摘要，检查抽样框与词项记录，重新训练总体二分类和 26 个主分类模型。`assign` 从原始底稿重建 v2.2 的展示副本，重复删除九处识别线索。`packets` 将展示副本转换为每篇的分组、候选刊证据信号和有效词数，检查与[已保存特征](../data/venue/signals.json)的一致性。仓库中不存英文原文。

`parity.json` 是含有匿名英文节选的本机临时比对文件。不要将其加入版本库。浏览器检查使用 Node.js、Playwright 和本机 Chromium，可用 `CHROME` 指定可执行文件。省略最后一个参数仍可测试页面交互、窄屏、筛选、导入、导出和评分规则下载。另见[两轮对照与中文 PDF 生成](paired-reproduce.zh.md)。

## 3　如何核对封存顺序

| 阶段 | 公开证据 |
|---|---|
| 入样与展示 | [设计](venue-protocol.zh.md)、[2022 年抽样指纹](../data/levels/draw.json)、[v2.2 输入](../data/venue/input.json)、[前三版输入](../data/levels/inputs.csv) |
| 中断与恢复 | [中断时行数及 SHA-256](../data/venue/restart.json)、[恢复前后诊断](../results/venue/restart.csv) |
| 评阅 | [v2.2 原始分项](../data/venue/ratings.csv)、[工作表指纹](../data/venue/review.json)、[前三版原始分项](../data/levels/ratings.csv) |
| 校准与查询 | [240 篇已标注校准文稿](../data/levels/training.csv)、[480 个不含期刊的查询](../data/levels/queries.csv)、[历史训练集各格样本量](../data/venue/history.csv) |
| 预测 | [参数](../results/venue/model.json)、[逐篇全向量](../results/venue/predictions.json)、[摘要](../results/venue/summary.csv)、[预测封存清单](../results/venue/lock.json)、[前三版封存清单](../results/levels/lock.json) |
| 揭晓与复核 | [期刊标签](../data/levels/outcomes.csv)、[出版及日期核对](../data/levels/registration.csv)、[逐篇评分、证据和预测](../results/venue/papers.csv) |

第一次运行按 `levels.lock record` 和 `venue.material record` 保存四份评阅。随后 `levels.lock split` 只生成训练集与查询。`levels.lock predict`、`venue.text packets` 和 `venue.freeze seal` 封存所有概率之后，才运行 `levels.lock reveal` 和 `levels.audit`。这几个动作只用于尚未公开标签的新实验。已发布的试验应使用 `replay`，禁止将公开标签重新隐藏后声称进行了新的盲测。

## 4　结果表如何对齐

| 文件 | 定义 |
|---|---|
| [论文](../results/venue/papers.csv) | 480 行。`q` 为 v2.2 内容初评，`*_p_AB` 为两组预测，`*_first` 为首选刊，`*_actual_p` 为实际刊物获分配的概率。`group_change`、`venue_change` 取联合减基准的命中指示量。 |
| [总体和领域](../results/venue/metrics.csv) | `rated` 为 v2.2 可评，`common` 要求四版均有分，`strict` 再从 v2.2 可评中筛选时间、首页线索和识别风险，`all` 保留全部文章。`field` 与 `field_common` 按前两个口径各自分方向。 |
| [配对变化](../results/venue/contrasts.csv) | `method` 减 `reference`。`group_gained` 与 `group_lost` 分别为两组判对与判错的新增篇数，`venue_gained` 与 `venue_lost` 对应首选刊名。各差值有自己的重抽区间。 |
| [主判据](../results/venue/criteria.json) | 概率损失、同分类 AUC、命中率和首选刊分别核对。主问题只比较 `combined` 与 `v22`。 |
| [可靠性](../results/venue/calibration.csv)、[判断阈值](../results/venue/selective.csv) | 预测概率每 0.1 分箱，末箱含 1。另列置信度从 0.5 至 0.9 时实际作答数和命中数，区间采用 Wilson 二项区间。 |
| [分差](../results/venue/separation.csv)、[期刊](../results/venue/journals.csv)、[主分类](../results/venue/categories.csv) | 分别检查原分与定位概率刻度、同一本刊的分布、每个分类的候选数和实际命中数。 |

[两刊条件结果](../results/venue/conditional_pairs.csv)和[命中转换](../results/venue/conditional_changes.csv)另作描述。逐对只取两刊在相同主分类均有可评分文章的部分，按两刊预测概率之和归一，保留原抽样份额。排序计算将条件概率保留 12 位小数以消除相等份额的浮点误差，AUC 按分类内两刊可比较的论文对数加权。部分指定组合另按主分类和实际刊名配对重抽，其余不计算区间。多个组合使用了同一篇论文，不合计命中数。

`topic` 可在没有初评分时单独用主题估计。四份评阅不全时 `ensemble` 回退至单次模型。所有依赖 v2.2 内容的模型遇到该版弃评时回退到设计先验，实际单篇工作流直接弃评。主结果始终保留原抽样期刊标签。若外部登记有出入，另记勘误和敏感性分析。

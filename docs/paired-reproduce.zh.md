# 如何复算同篇盲测

[追加分级版检验](levels-reproduce.zh.md)另有独立说明。本页介绍两轮主试验。公开文件包括原始评阅记录、校准标签、无检验标签的输入、逐篇预测、揭晓结果和出版核对。可以离线检查评分和统计。重新抽取证据另需元数据和首版 PDF。重新评阅会产生新的文字判断，不能用脚本保证与原评阅一致。

## 1　重放数值结果

从本地磁盘上的仓库根目录开始。用 Python 3.11 以上版本，保留断言检查。初次运行使用 Python 3.13.3、NumPy 2.5.5、SciPy 1.18.1、scikit-learn 1.10.0 和 Matplotlib 3.11.2。在不参与云同步的本机临时目录内建立环境和复算副本。

```sh
repo=$(pwd)
work=$(mktemp -d)
export TMPDIR="$work" XDG_CACHE_HOME="$work/cache" MPLCONFIGDIR="$work/mpl"
export PYTHONDONTWRITEBYTECODE=1 PIP_CACHE_DIR="$work/pip"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -m venv "$work/env"
. "$work/env/bin/activate"
python -m pip install -r requirements.txt
mkdir -p "$work/source"
git archive HEAD | tar -x -C "$work/source"
cd "$work/source"
python -m unittest discover -s tests -v
python -m paired.verify --replay
python -m paired.analyze
python -m paired.diagnostics
python -m paired.journals
python -m paired.quality
python -m paired.transfer stats
python -m paired.masking stats
python -m paired.physics_checks
python -m paired.physics_notes
python -m paired.figures
python -m paired.tables
python -m paired.interactive
python -m paired.verify
diff -qr "$repo/results/paired" results/paired
cmp "$repo/paired-comparison.html" paired-comparison.html
```

`verify --replay` 先核对两个时间段的入样清单，再从原始分项、2020 年校准标签、检验查询和冻结主题词频推算全部模型。重放预测的 `paired.freeze compute` 不读取检验结果。最后由验证程序读取真实期刊，使用另一套实现检查 AUC、准确率、对数损失、Brier 分数和逐刊配对。移动平台、数学库或求解器版本可能影响浮点末位。不能为通过散列验证而覆盖封存文件。

[物理公式与长正文核查](paired-physics.zh.md)另外给出一维高斯似然的差分检验和量子行走费舍尔信息的数值检验。它们不会进入评分拟合。

## 2　选一条记录试算

```sh
python -m paired.predict old 80 80 80 80 80 80 80
python -m paired.predict new 80 80 80 80 80 80 80 --reader repeat
python -m paired.predict anchor 80 80 80 80 80 80 80 --scope gr-qc
```

七项依次为 S、I2、I3、I4、V、D、P。原版、v2.1、证据分档版的代号是 `old`、`new`、`anchor`。`--reader` 决定使用哪一次评阅的概率校准。数字 80 只为演示。把一版的分项改用另一版权重，只能模拟换权重。量化完整版本差异需要重新独立阅读。输入任何单篇论文时，先记录所用材料和七项依据，不能用期刊模型反推应该给出的分数。

两组参照假定 A 或 B 对 C 各半。返回的 `reference_points` 为前者的概率乘以 100，`reference_percentile` 为全部主组校准分的百分位。`--scope` 另行给出三个专业刊之间的等先验分数模型，只适用于六个指定主分类。两个概率分母不能相加。所有校准都限于本次匿名节选深度。

## 3　检查文件与分母

| 文件 | 用途 |
|---|---|
| [配额](../paired/design.csv)与[抽样摘要](../data/paired/draw.json) | 表内为 2023 年主组配额。2020 年各格减半。同层三刊另行抽取。 |
| [片段索引](../data/paired/packets.csv)与[评阅输入校验](../data/paired/inputs.csv) | 随机编号、PDF 与片段文件散列、片段到原 PDF 页的映射、每种提示词的实际文件校验值。`long_form` 为 1 表示长正文复查。 |
| [首评原分](../data/paired/codex_ratings.csv)与[独立重评](../data/paired/repeat_ratings.csv) | 每轮每版 936 行初评和 24 行长正文。order 与 alias 分别为独立顺序和评阅编号，code 用来同篇配对。refs 为片段号，pages 为正文页。R 表示可能认出，L 表示发现直接线索，X 表示弃评。 |
| [训练集](../data/paired/training.csv)与[查询表](../data/paired/queries.csv) | 用 2020 年 240 篇拟合分组概率，72 篇拟合同层三刊。2023 年共有 480 加 144 条检验查询，查询表不含刊名。 |
| [首评预测](../results/paired/codex/predictions.json)与[复测预测](../results/paired/repeat/predictions.json) | 各有 624 个向量。q 为初评分，p 为主组 A 或 B 的概率，learned 是额外的七项逻辑回归，prob 是给定主分类和本次候选集的刊名概率。long 用同版短材料的校准曲线，仅作阅读深度诊断。 |
| [真实结果](../data/paired/outcomes.csv)与[出版记录](../data/paired/registration.csv) | 以预设抽样标签为主结果。使用 Crossref 的 ISSN、类型和日期作复核。首版早于在线和登记日期、无首页出版线索、登记完全对应时，source_clean 为 1。 |
| [首评逐篇表](../results/paired/codex_papers.csv)与[复测逐篇表](../results/paired/repeat_papers.csv) | 每轮 936 篇，各版分项、原分、条件概率、证据页与链接横向排列。训练文章的预测栏留空。模型后备概率可能保留在弃评行，正式评分分析排除缺项。 |
| [分组指标](../results/paired/metrics.csv)与[差值](../results/paired/contrasts.csv) | old_new 和 old_anchor 分别要求相应两版有分。common 要求同轮三版均有分，both_readers 要求两轮三版均有分。all 把本版弃评按各半处理。early 再要求符合时间和线索排除条件。field 使用分领域共同样本，field_AB 只比较原版与 v2.1。 |
| [分数集中程度](../results/paired/concentration.csv)、[逐项贡献](../results/paired/gap_contributions.csv)、[路径分解](../results/paired/decomposition.csv) | 区分同篇分项范围、期刊内分布、不同期刊中位数范围。分项加权贡献之和等于两组平均分差，中位数没有这样的可加性。 |
| [同分类刊物对](../results/paired/journal_pairs.csv)、[同层三刊](../results/paired/scope.csv)、[长正文](../results/paired/long.csv) | 直接比较给定刊物对、等额三选一、预选长材料重评。各表的统计单位不同。 |

[跨轮校准诊断](paired-transfer.zh.md)单独检验新评阅者照用第一轮概率曲线、先统一均值与尺度、用自己的校准标签拟合三种办法，并报告两次概率简单平均的结果。[逐个检验向量](../results/paired/transfer_predictions.csv)与[配对统计](../results/paired/transfer_contrasts.csv)可用于交叉核对。

主组内的 `prob` 按期刊所属组的预测概率乘以同主分类同组训练频率。这只是在刻意配额的候选期刊之间分配概率。部分主分类只纳入少量刊物，因此不作普遍性的 34 刊首选指标。未另作说明时，正文涉及的 AUC 为先在每个主分类内计算再按原定篇数加权。程序同时保留忽略主分类的 pooled AUC。

[评分与统计公式](paired-principles.zh.md)给出加权界限、配对分解和逻辑回归。Bootstrap 区间的随机种子为 20261222。字段 lo 和 hi 表示对应指标的 95% 区间。只有在预先选定的重点刊物对上计算逐刊区间，其他刊物对只作描述。单格样本很少时，重抽区间可能低估不确定性。

## 4　重建匿名材料

先按[原项目步骤](reproduce.zh.md)完成环境配置、快照下载和 `scripts.build_frame`。文件 `"$work/real/eligible.csv"` 必须与[固定快照校验值](../data/frame.json)一致。在前述独立源码副本中运行以下命令。下载只使用公开首版来源，共需数 GB 临时空间。请遵守论文和数据源各自的许可及使用规则。

```sh
python -m paired.draw "$work/paired" "$work/real/eligible.csv"
python -m scripts.fetch "$work/paired" --jobs 3
python -m paired.evidence "$work/paired" --archive "$work/arxiv317.zip" --pack "$work/packets"
python -m paired.packet_check "$work/packets" --work "$work/paired"
cmp "$repo/data/paired/packets.csv" data/paired/packets.csv
```

文本提取使用 Poppler 26.02.0 的 `pdftotext -enc UTF-8`。版本变化可能改变断行和可用片段。先检查 PDF 校验值，再检查片段散列和页码。`mask_only.json` 用于去标识和日期比对，不能交给评阅者。揭晓前保管的对照表可由公开训练和检验标签重建。原论文全文、原始英文片段和个人研究背景不随代码分发。

## 5　组织新的评阅

公开的答案适合核对已发表的结果。做新的泛化检验应使用新的未揭晓样本。预先固定主指标和失败处理规则，在评分端完全隔离各版本，只提供本版提示词、统一的[输出说明](../paired/reading-instructions.zh.md)及匿名材料。

原始附件的所有者可用 `python -m paired.readers prepare` 传入目标目录、`--old` 原附件、`--pack` 材料目录和 `--engine` 轮次重建本轮顺序。分配给每位评阅者的单独目录中有 `rubric.txt`、`guide.md`、`cards.jsonl`、`read.py`。使用 `read.py rubric` 阅读全文，`read.py next 8` 取下一组，`read.py submit` 从标准输入提交，`read.py status` 查看进度。每行评分均来自内容判断，程序不自动给出物理分。

`paired.readers record` 汇总后，`paired.freeze split` 仅公开校准结果。`paired.freeze predict` 写入预测及校验清单。全部计划的评阅轮次和预测封存后，`paired.freeze reveal` 才会写出留出标签。不可在既有封存目录内覆盖预测。`paired.audit` 用来重新核实 DOI，外部登记会随时间变化，应保留原始版本。

新评阅无需提供个人背景。重建匿名材料后，可以执行以下命令以公开提示词、相同匿名证据和独立顺序组织一次新的练习。

```sh
python -m paired.readers prepare "$work/public-review" --pack "$work/packets" --engine codex --public-copy
python -B "$work/public-review/juniper/read.py" status
```

[原版公开副本](../prompts/paired/original-public.zh.txt)与原件仅有私人相关性填写段的区别，可用于自己的新实验。更换原文后必须单列版本和散列，不能声称与原附件逐字相同。阅读[(1) 预设方案](paired-protocol.zh.md)、[(2) 上下文隔离](paired-readers.zh.md)、[(3) 复测安排](paired-replication.zh.md)可以核对设计如何演进。

## 6　报告与离线工具

[原项目复算说明](reproduce.zh.md)介绍了 Chromium、Playwright 和可嵌入中文字体的准备方法。在同一临时环境中执行以下命令。

```sh
node paired/test_interactive.cjs paired-comparison.html
python -m paired.report "$work/paired-report.html"
node scripts/export_report.cjs "$work/paired-report.html" "$work/paired-report.pdf"
```

当前报告合并了两轮主试验、固定分级试验与完整 v2.2 检验。报告直接使用仓库发布的指标和矢量图。若从头生成这些文件，请先完成[分级复算](levels-reproduce.zh.md)和[最新系统复算](venue-reproduce.zh.md)。重建 PDF 后逐页检查字形、搜索和复制、表格和矢量图边界。浏览器版本、可用字体和生成日期可能改变 PDF 字节。程序中的排版预检只接受独立临时目录，不参与公开统计和正式 PDF 导出。

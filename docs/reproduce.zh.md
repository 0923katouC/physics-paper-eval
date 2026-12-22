# 复算、数据字典与重评

**重放三轮预测无需下载论文或使用 API 密钥。** 公共仓库包含首版评分、匿名查询、训练标签、模型、揭晓前向量和揭晓后的核对数据。重新抽样才需要下载元数据。重新评阅还需取得论文，可能产生不同的语义判断。

## 1　验证已经发布的结果

从仓库根目录开始。最低版本为 Python 3.11。原实验使用 Python 3.13.3、NumPy 2.5.5、SciPy 1.18.1、scikit-learn 1.10.0、Matplotlib 3.11.2、FontTools 4.69.1 和 Poppler 26.02.0。以下示例使用 macOS 或 Linux 命令行，临时目录应在本地磁盘，避开云同步路径。不要以 `python -O` 运行，部分校验使用断言。

```sh
work=$(mktemp -d)
export TMPDIR="$work" XDG_CACHE_HOME="$work/cache" MPLCONFIGDIR="$work/mpl"
export PYTHONDONTWRITEBYTECODE=1 PIP_CACHE_DIR="$work/pip"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -m venv "$work/env"
. "$work/env/bin/activate"
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m scripts.verify
python -m scripts.validate verify
python -m scripts.lock replay "$work/replay"
python -m scripts.match replay
python -m scripts.validate replay
```

最后三个命令只读发布的输入，向临时目录重新写入概率并逐字节比较。首轮同时重新拟合分数模型。第二轮重新计算四刊分数参数，使用已发布的主题模型。第三轮调用已封存指数。`scripts.validate verify` 连带验证三轮封存文件。浮点运算的末位可能受平台影响，若不一致，应先逐项比较，避免覆盖原记录。

| 年份 | 封存文件 | 匿名输入 | 各模型完整概率 | 揭晓结果 |
|---|---|---|---|---|
| 2024 | [lock.json](../results/lock.json) | [评分](../data/ratings.csv) · [查询](../data/queries.csv) | [JSON Lines](../results/predictions.jsonl) | [原表](../data/outcomes.csv) · [核实后](../results/cases_verified.csv) |
| 2025 | [lock.json](../results/matched/lock.json) | [评分](../data/matched/ratings.csv) · [词频](../data/matched/queries.json) | [JSON](../results/matched/predictions.json) | [原表](../data/matched/outcomes.csv) · [一条 DOI 修复](../data/matched/doi_repairs.csv) |
| 2026 | [lock.json](../results/validation/lock.json) | [评分](../data/validation/ratings.csv) · [词频](../data/validation/queries.json) | [JSON](../results/validation/predictions.json) | [原表](../data/validation/outcomes.csv) · [登记](../data/validation/crossref.csv) |

以下步骤会重写统计表和派生文件。为了和原件对照，先导出另一份源码。推断、校验及生成统计均从这份副本的根目录运行。

```sh
repo=$(pwd)
mkdir "$work/source"
git archive HEAD | tar -x -C "$work/source"
cd "$work/source"
python -m scripts.evaluate
python -m scripts.robustness
python -m scripts.corrected
python -m scripts.reread "$work" --summary
python -m scripts.matched_stats
python -m scripts.validation_stats
python -m scripts.tables
python -m scripts.usage_stats
python -m scripts.atlas
python -m scripts.figures
python -m scripts.calculator
python -m scripts.bundle
python -m scripts.validate verify
diff -qr "$repo/results" results
cmp "$repo/calculator.html" calculator.html
cmp "$repo/prompts/physics-paper-eval-v2.1.txt" prompts/physics-paper-eval-v2.1.txt
```

期刊登记核实在预测封存后完成。`scripts.evaluate` 保留原始 DOI 规则结果。`scripts.corrected` 生成登记核实结果，仅更新对照标签。复评统计直接使用已公布的两批分项。图形在不同字体、系统和 Matplotlib 版本下可能出现文件差异。

## 2　逐篇记录的数据字典

[all_papers.csv](../results/all_papers.csv) 每篇一行。导入表格软件时，把 `id`、`blind`、`pages` 和 `doi` 设成文本，避免丢失末尾或前导零。对应的[分组统计](../results/item_means.csv)只计算有分论文。分组维度包含大领域、主分类、任务、期刊和定位组，不能把同一批各维度篇数相加。

| 字段 | 含义 |
|---|---|
| cohort、year | train 为 338 篇校准稿。test、open、matched、validation 依次为 323、120、304、204 篇。年份来自 arXiv 首版编号，实际提交日可能在前一月末。 |
| blind、id、category、field | 遮蔽编号、arXiv 编号、元数据主分类、[映射的大方向](../paper_eval/catalog.py)。 |
| task、flag、pages、evidence | 主要研究任务、可能认出 R 或直接线索 L、从 1 起计的 PDF 页码、首评保留的结论与限制。标记空白表示当时未发现风险。 |
| S、I2、I3、I4、V、D、P | 七个节选分项，范围 0–100。[分项权重](weights.zh.md)另列。 |
| weight_coverage、q、q_adj、q_old_weights | 有效原权重百分比、原分、领域比较分、同样七项用旧权重重算的分数。弃评留空。 |
| journal、position、kind、container | 刊名代码、预设组别、登记类型和实际发表载体全名。OTHER 表示 34 刊之外。首轮开放组包括 3 篇会议文章。 |
| v1_date、online、page1、doi_repaired | 首次提交日、在线日期、首页出版线索、是否修正原 DOI。未知日期留空。首页标记来自自动筛查，与评阅时的 L/R 分开。 |
| model、first、second、third、first_probability | 每轮当时的主模型、前三刊及首选概率。开放组保留名单外概率。2025 为直接合并，2026 为校准版。 |
| p_other、p_A、p_B、p_C | 首轮名单外余量、已知在候选集内时的三组概率。四刊模型没有名单外项和 A 组候选。 |
| binary_hit、first_hit、top3_hit | A 或 B 对 C、具体首选和前三是否正确。1 表示正确，0 表示未命中，缺分或任务不适用留空。开放组具体刊名对名单外一律判错。 |
| arxiv_url、doi、doi_url、pdf_sha256 | 首版论文及证据第一页、核对后的 DOI 与链接、首版 PDF 文件校验值。 |

汇总表的训练稿和弃评稿不显示正式预测。首轮开放组有一篇弃评。对全部 117 篇期刊文章评估时，原封存向量保留方向先验作为后备，真实刊物在名单外，首选与前三均未命中。若只读取非空命中字段，期刊分母为 116。2026 年 1 篇弃评的封存向量为均匀占位，四刊评估分母为 203。每轮分母见[首轮表](../results/verified_venue.csv)、[第二轮表](../results/matched/metrics.csv)和[第三轮表](../results/validation/metrics.csv)。

## 3　用自己的论文试算

```sh
python -m paper_eval score examples/example.json
python -m paper_eval predict gr-qc 80 80 80 80 80 80 80 --pair PRL/PRD
python -m paper_eval predict astro-ph.CO 80 80 80 80 80 80 80 --sample panel
python -m scripts.scope gr-qc excerpt.txt 80 80 80 80 80 80 80
```

80 分为人工算例。请把最后一行的 `excerpt.txt` 换成本地去标识的英文首版节选。七个整数顺序为 S、I2、I3、I4、V、D、P。默认 `population` 使用 2019–2022 年具有单一 DOI 的合格记录的历史频率。`panel` 重放配额样本。`--pair` 比较两个预设刊名。`scripts.scope` 仅限规定的八个主分类，使用已保存的主题模型。加载英文停用词需要 scikit-learn。

[JSON 算例](../examples/example.json)展示三张独立评分表。缺项写“不适用”“材料不足”或 null。只有摘要时将 `depth` 设为 `abstract`。整体可信度缺少决定性材料时将 `blockers` 设为非空列表。程序只计算输入，不会替用户审查核心命题。

## 4　从固定快照复建三轮抽样

沿用第一节的临时目录和独立源码副本。下载 [Cornell arXiv 第 317 版](https://www.kaggle.com/datasets/Cornell-University/arxiv/versions/317) 原始 ZIP，文件约 1.93 GB。若下载入口变化，可从该版本页面取得相同文件。以下命令先核对[存档校验值](../data/frame.json)。默认复用已发布的 APS 短 DOI 对照表，不访问动态登记数据。

```sh
cd "$work/source"
curl -fL 'https://www.kaggle.com/api/v1/datasets/download/cornell-university/arxiv?datasetVersionNumber=317' -o "$work/arxiv317.zip"
python -c 'import sys,json; from paper_eval.catalog import file_hash; assert file_hash(sys.argv[1]) == json.load(open("data/frame.json"))["archive_sha256"]' "$work/arxiv317.zip"
python -m scripts.build_frame "$work/arxiv317.zip" "$work/real"
python -m scripts.matched_data prepare "$work/matched" --archive "$work/arxiv317.zip" --first "$work/real"
python -m scripts.matched_data draw "$work/matched" --first "$work/real"
python -m scripts.validation_draw "$work"
python -m scripts.source_check "$work" --sampling-only
python -m scripts.matched_data fit "$work/matched"
cmp "$repo/results/matched/topics.json" results/matched/topics.json
python -m scripts.validate verify
```

`validation_draw` 还会用 2025 年的实际标签和原始预测重新估计指数。最后的 `fit` 用 54,404 篇摘要重新训练词表和逻辑回归。训练依赖数值库，跨平台出现差异时应对照各刊样本量、词表、系数和概率。原始封存模型不依赖重训。

如需更新登记信息，使用另外一份副本。`python -m scripts.check_ads "$work/ads.html"` 核查 ADS 期刊代码。`python -m scripts.index_aps "$work"` 和 `python -m scripts.aps_remaining "$work"` 遍历 [Crossref 的 APS 前缀](https://api.crossref.org/prefixes/10.1103/works)并核对遗漏。将 `--aps "$work/aps_resolved.csv"` 传给 2025 年 draw，`--aps "$work/aps.csv"` 传给 2026 年抽样。目录、登记与引用计数会变化，应记录新日期。

## 5　重读论文与核对来源

完成抽样后，使用 Poppler 的 `pdftotext`。`scripts.fetch` 读取公开存储中的 v1 PDF，网络和临时存储需求较大。先选小批量核验，完整下载时按各篇许可和数据源使用条款操作。重新获取的某篇 PDF 若被替换或撤回，保留失败记录，不得用最新版本冒充首版。

```sh
python -m scripts.fetch "$work/real" --jobs 2 --limit 5
python -m scripts.cards "$work/real" 1 5 --range
python -m scripts.cards "$work/real" 1 --more
```

对三轮各运行 `python -m scripts.fetch`，传入 `"$work/real"`、`"$work/matched"`、`"$work/validation"`，省去 `--limit` 后可做以下核验。页码校验只检查文件散列、是否有相应页和页面是否有文字，语义需要另行审查。

```sh
python -m scripts.source_check "$work"
python -m scripts.verify --work "$work/real"
python -m scripts.match read "$work/matched" 1 2
python -m scripts.validate read "$work/validation" 1 2
python -m scripts.match queries "$work/matched"
python -m scripts.validate queries "$work/validation"
python -m scripts.validate verify
```

若要重新取得逐篇 [Crossref 数据](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)，在实验副本中执行 `python -m scripts.audit "$work/arxiv317.zip" "$work/real"`、`python -m scripts.matched_stats --audit "$work/matched"` 和 `python -m scripts.validation_stats --audit "$work/validation"`。三条原 DOI 错误的修复依据在[首轮结果](results.zh.md)和[后两轮结果](forecast.zh.md)。

### 新一轮盲评

公开答案已可查，原样本适合复算。测量独立预测力时请另选时间段或重新抽样，由独立保管者控制答案。先固定抽样框、任务、截止日、主指标、缺失处理和对照组。不得在原发布目录覆盖封存记录。评分表的行格式见 [ratings.py](../scripts/ratings.py)。T、M、N、O、E、D 分别代表理论、方法、数值、观测、实验、数据产品，X 表示弃评。

```text
1 T 80,78,85,74,82,88,84 4,6 在限定近似下给出可检验的频率修正
2 X - - 没有可定位的正文结果
```

工作表只在本地临时目录保存，先评正文再揭晓身份。首轮导入用 `scripts.ratings`，复评用 `scripts.reread`。`scripts.lock` 的 `split` 阶段只开放训练标签和待测分类，`predict` 写入预测与封存文件。后两轮分别由 `scripts.match` 与 `scripts.validate` 提供 `read`、`rate`、`queries`、`predict`、`verify` 和 `reveal`。先让外部保管者见证散列或发布预测提交，再运行 `reveal`。发表结果揭晓后不得回写初评，也不能用真实期刊给缺项补分。

## 6　后续用途的追加核查

只复算[引用用途结果](usage.zh.md)需执行 `python -m scripts.usage_stats`，它会先核对配对表和标注表的散列，再合并早期论文评分。重做标识符搜索还需前三轮首版 PDF 的提取文本，以及用于比对作者姓氏与名首字母的元数据快照。以下命令在已有全文的临时副本内执行。

```sh
python -m scripts.usage_pairs "$work"
cmp "$repo/data/usage_pairs.csv" data/usage_pairs.csv
python -m scripts.usage_context "$work" 1 6 11 68 --room 270 --hits 6
python -m scripts.usage_grade "$work"
python -m scripts.usage_stats
```

[原配对清单](../data/usage_pairs.csv)中的 earlier 与 later 为前后两篇的 arXiv 编号。days 是首次提交日间隔，ref_page 指后文首次出现明确标识符的物理页。primary 等于 1 时用于每篇前文一条的主比较。author_match 的 possible 表示有姓名近似匹配，incomplete 表示存在不完整作者项且没有发现匹配，none 表示未检出。公开表不收录作者名单或原文句子。

`scripts.usage_context` 只辅助寻找可能的上下文，编号范围、跨页、附录和同年多篇均需人工核对。`--query` 可按自定义正则补查。已公布的[逐对标注](../data/usage_labels.csv)包括分类、后文正文页码和一句理由。标注页与参考文献页可不同。若在其他样本复用，工作表按配对顺序以“序号 分类 页码 理由”填写，严禁依据未找到的引用给前文判零分。

## 7　离线计算器和中文报告

图表由 Matplotlib 导出为 PDF 与 SVG。中文报告使用 FontTools 筛选可嵌入的中文字形，以 Playwright 在离线 Chromium 中打印。重建报告时应选有子集嵌入许可、覆盖简体中文的字体。默认尝试 macOS 的华文黑体，也可用 `REPORT_FONT_400` 和 `REPORT_FONT_600` 指定相应的 TrueType 字体文件。若已有本机 Chromium，可设置 `CHROME` 为它的可执行文件。

```sh
npm install --prefix "$work/ui" playwright
export NODE_PATH="$work/ui/node_modules"
export PLAYWRIGHT_BROWSERS_PATH="$work/browsers"
"$work/ui/node_modules/.bin/playwright" install chromium
node scripts/test_calculator.cjs
python -m scripts.print_report "$work/report.html"
node scripts/export_report.cjs "$work/report.html" "$work/report.pdf"
```

浏览器测试覆盖 949 篇有分待测论文、两篇弃评筛选、算例、缺分处理、三表和四种视口宽度。重新打印后请逐页检查中文可见性、复制与检索、表格和图形边界。字体、浏览器和打印时间可改变 PDF 字节，PDF 文件散列不作为科学结果一致的判据。

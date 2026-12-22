# Physics Paper Eval · 物理与天文论文评价

一套面向物理与天文学的中文同行评阅提示词和期刊预测基准。读一篇论文时，先确定它让哪些物理问题有了新答案，再判断证据是否支持这些答案。批量实验另行检验首版内容对已发表期刊定位的预测力。

**2024 分层检验**　两组期刊定位判对 261/323（80.8%），仅使用主分类为 213/323（65.9%）。按三个定位组判对 242/323，首选具体刊名判对 87/323。开放抽样中 117 篇期刊文章有 59 篇落在候选集内，具体刊名首选命中 22/117。评分可辅助区分期刊定位，不能据此断定真实物理价值。

[详细结果](docs/results.zh.md) · [逐刊统计](docs/atlas.zh.md) · [逐篇核对](results/cases_verified.csv) · [下载离线计算器](https://raw.githubusercontent.com/0923katouC/physics-paper-eval/main/calculator.html) · [复算说明](docs/reproduce.zh.md)

## 阅读与复用

- [单篇深评与批量评价提示词](prompts/physics-review.zh.md)
- [匿名首版节选评阅](prompts/blind.zh.md)
- [分项、权重与算例](docs/weights.zh.md)
- [研究设计与冻结规则](docs/protocol.zh.md)
- [34 刊目录及方向](data/journals.tsv) · [ADS 代码核对](data/ads_directory.csv)
- [五组后续物理证据](docs/outcomes.zh.md)
- [留出组物理命题核验](docs/evidence.zh.md)
- [同评阅者复评和身份线索排除](docs/addendum.zh.md)
- [2025 年专项检验设计](docs/matched-protocol.zh.md)

## 结果可追溯性

[预设协议](https://github.com/0923katouC/physics-paper-eval/commit/737881b) → [抽样摘要](https://github.com/0923katouC/physics-paper-eval/commit/5f9292a) → [首次评阅](https://github.com/0923katouC/physics-paper-eval/commit/adb5f98) → [揭晓前概率](https://github.com/0923katouC/physics-paper-eval/commit/0e7cb60) → [原始答案](https://github.com/0923katouC/physics-paper-eval/commit/f4e581a) → [登记修订记录](results/registration_changes.csv)。

分层抽样与按实际频率抽样用不同的分母。期刊概率只在指定的已发表样本框中解释。完整物理评价包含当前证据和核心命题核对。

## 使用与许可

复制所需的提示词，填入文献、版本和任务。盲评时只给评阅者匿名资料。仓库原有代码、提示词、文档和自制结果按 [MIT](LICENSE) 开放。[arXiv 快照](https://www.kaggle.com/datasets/Cornell-University/arxiv)的元数据按 CC0 提供。外部论文及其他第三方资料各自保留原有许可。仓库不分发全文。

A Chinese physics and astronomy review rubric with separate historical contribution, present value and reliability assessments. Published venue prediction is evaluated separately. See the [protocol](docs/protocol.zh.md) and [rubric](paper_eval/rubric.json).

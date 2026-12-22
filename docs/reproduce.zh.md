# 复现与重新评阅

## 复算已经封存的预测

在仓库根目录用 Python 3.11 或以上运行。生成初次实验使用 Python 3.13.3、NumPy 2.5.5、Matplotlib 3.11.2 和 Poppler 26.02.0。评分和预测只用标准库。统计与绘图依赖 requirements.txt。使用系统临时目录保存环境及复算副本。

```sh
work=$(mktemp -d)
python3 -m venv "$work/env"
. "$work/env/bin/activate"
export PYTHONDONTWRITEBYTECODE=1
export MPLCONFIGDIR="$work/mpl"
export XDG_CACHE_HOME="$work/cache"
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m scripts.lock verify
python -m scripts.lock replay "$work/replay"
python -m scripts.evaluate
python -m scripts.robustness
python -m scripts.corrected
python -m scripts.reread "$work" --summary
python -m scripts.verify
python -m scripts.atlas
python -m scripts.figures
python -m scripts.calculator
```

第一步验证封存文件散列。第二步只读取匿名分项、训练标签、查询分类和历史频数，重新生成模型与逐篇概率，逐字节比较。运行统计程序才会读取揭晓结果。若 Python 或系统数学库不同，浮点末位有可能发生变化，需另查数值差异。已经封存的文件不要覆盖。

```sh
python -m paper_eval score examples/example.json
python -m paper_eval predict gr-qc 80 80 80 80 80 80 80 --pair PRL/PRD
python -m paper_eval predict astro-ph.CO 80 80 80 80 80 80 80 --sample panel
```

算例是人工设定的输入。七个初评分数的顺序固定为 S、I2、I3、I4、V、D、P。默认 population 为有单一 DOI 的物理天文样本的历史频率。panel 为实验分层比例。输入完整三表时用 [JSON 算例](../examples/example.json) 的格式，缺项写“材料不足”“不适用”或 null。输入为摘要时设置 depth 为 abstract。C 缺少决定性材料时将 blockers 填为非空列表。输出保留内部精度。

## 核对重新抽样

要验证抽样，先在本地临时目录准备独立源码副本。只对副本操作，保持公开封存表不变。下载 [第 317 版](https://www.kaggle.com/datasets/Cornell-University/arxiv/versions/317) 的 arxiv-metadata-oai-snapshot.json 所在 ZIP，按 [frame.json](../data/frame.json) 校验。抽样只需要元数据，无需下载论文。以下命令从仓库根目录开始。

```sh
git archive HEAD | tar -x -C "$work"
cd "$work"
curl -fL 'https://www.kaggle.com/api/v1/datasets/download/cornell-university/arxiv?datasetVersionNumber=317' -o metadata.zip
python -m scripts.build_frame metadata.zip private
python -m scripts.check_ads private/ads.html
python -m scripts.lock verify
```

抽样后核对 private/key.csv、private/cells.csv 的 SHA-256 与 [draw_hashes.json](../data/draw_hashes.json)。ADS 目录可能更新。题名、作者、私人资料、PDF 文本及查询缓存均无需进入 Git。

## 重读证据与开展新的盲测

从头重评会产生新的评分记录。程序能够重放抽样与数值计算，不能保证另一名评阅者逐分复现语义判断。研读者只应接触匿名材料，不能提前读取公开的预测与答案。严肃的复测应更换尚未公开答案的时间段或另抽样本，并由独立保管者控制对照表。

使用 Poppler 的 pdftotext，按需从 Kaggle 的公开存储读取首版 PDF。先试小批次。此操作需要网络与几 GB 临时磁盘。获取 PDF 后仍须遵守每篇文章的许可。

```sh
python -m scripts.fetch private --jobs 2 --limit 5
python -m scripts.cards private 1 5 --range
python -m scripts.cards private 1 --more
```

评阅者可按 [ratings.py](../scripts/ratings.py) 的行格式输入任务、七个分数、页码和证据。T、M、N、O、E、D 分别代表理论、方法、数值、观测、实验和数据产品。X 表示弃评。R 表示能辨认论文，L 表示看到了直接刊名线索。正文页码按 PDF 文件从 1 计数。公开表以随机编号取代行号。工作表只在临时目录保存。

新实验应使用独立目录，不带原实验的 results/lock.json。按顺序运行以下命令，每一步保留独立版本记录。

```sh
python -m scripts.ratings private private/worksheet.txt --publish
python -m scripts.reread private 1 2 3
# 完成独立编号的复评工作表后，再导入全部 60 行
python -m scripts.reread private --sheet private/repeat.txt
python -m scripts.lock split private
python -m scripts.lock predict
python -m scripts.lock verify
```

先让第三方保存预测散列，或推送封存提交，再由保管者揭晓。

```sh
python -m scripts.lock reveal private
python -m scripts.audit metadata.zip private
python -m scripts.evaluate
python -m scripts.robustness
python -m scripts.corrected
python -m scripts.reread "$work" --summary
python -m scripts.verify
python -m scripts.atlas
python -m scripts.figures
python -m scripts.calculator
```

[Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) 用于核对 DOI、刊名、文献类型、时间和登记引用数。日期采用 PDF 首版提交记录与可用的期刊日期。引用数随时间变化。复算已发表的报告直接读取发布的 crossref.csv，重新查询须记录新的日期。

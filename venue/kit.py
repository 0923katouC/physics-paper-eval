"""Build a reproducible, self-contained reader kit from a verified release."""
import argparse
import hashlib
from pathlib import Path
import posixpath
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from paper_eval.catalog import ROOT
from venue.freeze import verify


FILES=(
    "LICENSE",
    "venue-calculator.html",
    "paired-comparison.html",
    "docs/paired-report.zh.pdf",
    "docs/weights.zh.md",
    "docs/workflow.zh.md",
    "docs/venue-results.zh.md",
    "docs/venue-tables.zh.md",
    "docs/figures/venue-fields.svg",
    "docs/figures/venue-reliability.svg",
    "docs/figures/venue-separation.svg",
    "paper_eval/rubric.json",
    "examples/v2.2.json",
    "prompts/physics-paper-eval-v2.3.txt",
    "prompts/physics-paper-eval-v2.2.txt",
    "prompts/blind-v2.2.zh.md",
    "prompts/claim-check.zh.md",
    "venue/single.zh.txt",
    "data/journals.tsv",
    "paired/design.csv",
    "results/venue/metrics.csv",
    "results/venue/contrasts.csv",
    "results/venue/papers.csv",
    "results/venue/conditional_pairs.csv",
    "results/venue/selective.csv",
    "results/venue/journals.csv",
    "results/venue/categories.csv",
    "results/venue/separation.csv",
    "results/venue/restart.csv",
    "results/levels/criteria.csv",
    "results/paired/two-rounds.csv",
)
HOME="https://github.com/0923katouC/physics-paper-eval"
GUIDE="""物理与天文论文评价 2.3

单篇评价
一般评价使用 prompts/physics-paper-eval-v2.3.txt。复现测试时给评阅者独立提供完整 v2.2 及匿名首版材料，按 venue/single.zh.txt 保存七项与证据。缺核心正文时弃评。先封存初评分，再讨论期刊。

单篇定位
用本地浏览器打开 venue-calculator.html。按顺序输入 S、I2、I3、I4、V、D、P。需要主题时另提供已经去掉身份信息的同一份英文片段。结果只在所选主分类的候选刊内有效，两组设计份额各半。输入的分项和文本不会由计算页面上传。

检查结果
在“盲测复查”中按方向或期刊查看 2022 年评语、错误与原始论文链接。paired-comparison.html 对照原版、v2.1 及两种分档方案。docs/paired-report.zh.pdf 说明验证结果和证据边界。表格以 UTF-8 编码。

核对实际物理贡献
在揭晓后使用 prompts/claim-check.zh.md。分别保留发表时贡献、当前价值、可信度与核心命题状态。期刊去向不能替代这些判断。

该包提供已计算结果和离线工具。完整代码、数据、文件校验及方法见版本库。
{home}/tree/v2.3.0
{home}/blob/v2.3.0/docs/workflow.zh.md
{home}/blob/v2.3.0/docs/venue-reproduce.zh.md

本项目原创内容采用 MIT 许可。第三方文献和资料沿用各自许可，未随包分发论文全文。
""".format(home=HOME)


def build(path):
    verify()
    source={name:(ROOT/name).read_bytes() for name in FILES}
    # Preserve internal paths. Point missing source files at the versioned repository.
    for item in FILES:
        if not item.endswith(".md"):continue
        def destination(m):
            link=m[1]
            if link.startswith(("https://","http://","#","mailto:")):return m[0]
            dest=posixpath.normpath(posixpath.join(posixpath.dirname(item),link))
            return m[0] if dest.split("#")[0] in FILES else "]("+HOME+"/blob/v2.3.0/"+dest+")"
        source[item]=re.sub(r"\]\(([^)\s]+)\)",destination,source[item].decode()).encode()
    source["START-HERE.txt"]=GUIDE.encode()
    lines=[hashlib.sha256(raw).hexdigest()+"  "+name for name,raw in sorted(source.items())]
    source["SHA256SUMS"]=("\n".join(lines)+"\n").encode()
    with ZipFile(path,"w",compression=ZIP_DEFLATED,compresslevel=9) as z:
        for name,raw in sorted(source.items()):
            info=ZipInfo("physics-paper-eval-2.3/"+name,date_time=(2026,12,28,0,0,0))
            info.create_system=3
            info.external_attr=0o100644<<16
            z.writestr(info,raw,compress_type=ZIP_DEFLATED,compresslevel=9)
    with ZipFile(path) as z:
        assert len(z.infolist())==len(source) and z.testzip() is None
        for name,raw in source.items():
            assert z.read("physics-paper-eval-2.3/"+name)==raw
    print("Verified standalone release kit",len(source),"files",path.stat().st_size)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("dest",type=Path)
    build(p.parse_args().dest)

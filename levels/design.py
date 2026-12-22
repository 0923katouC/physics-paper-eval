"""Independent 2022 extension after inspecting unlabeled score concentration."""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
from shutil import copyfile

from paper_eval.catalog import ROOT,CLASS,rows,write,file_hash
from paired.draw import checked,save,quota
from paired.prompt import ANCHOR,FOLDER,replace_section

HERE=Path(__file__).resolve().parent
DATA=ROOT/"data/levels"
OUT=ROOT/"results/levels"
DRAFT=FOLDER/"physical-levels.zh.txt"
SCORES=(0,25,45,60,75,90,100)
ARMS=("old","new","level")
ROOMS=("orbit","spectrum","pulse")
SEED="physics-levels-independent-2022-r1"


def h(tag,item):
    return hashlib.sha256(f"{SEED}|{tag}|{item}".encode()).hexdigest()


def document():
    t=ANCHOR.read_text(encoding="utf8")
    t=t.replace("按物理证据分档的对照版","物理成果分级版")
    t=replace_section(t,"### 6.5","## 七",(FOLDER/"ordinal-innovation.zh.md").read_text(encoding="utf8"))
    t=replace_section(t,"### 8.1","H 的人工评分需要",(FOLDER/"ordinal-uses.zh.md").read_text(encoding="utf8"))
    t=t.replace("先选任务，再读材料。","""先选任务，再读材料。学术质量采用第 6.5 和 8.1 节的证据等级。先判断每项满足的物理条件，再用第 7.1 节的固定表换算。除明确标明的独立指标外，不直接猜测百分制分数。""")
    t=t.replace("每项以百分制填写，同时记录","每项先定等级，按第 7.1 节换成分数后再计算。同步记录")
    t=t.replace("三表单项与创新子项按百分制填写并分别加权。","两张学术表逐项列出证据等级与转换后的百分制分数，再分别加权。可信度按第九节直接用百分制。")
    t=t.replace("1. 所有单项直接按 0—100 分评分，不再使用五分制后换算。不得以 60 分为默认下限，也不要求每个维度必有高分或低分。",
        """1. 对 S、I1、I2、I3、I4、V、D、P 八个最小评分项，先给出满足的具体物理条件，再按以下固定刻度换算。等级表示发生了哪种知识变化或证据支持到哪一步。禁止报告两级之间的小数等级、临时调整刻度、按题目调分或先确定总分再拼分项。

| 证据等级 | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 计入公式的分数 | 0 | 25 | 45 | 60 | 75 | 90 | 100 |

等级 3 是局部但成立的实质成果，4 是独立可用的明确进展，5 要有使关键判断或能力改变的证据，6 要有直接支持最高档描述的事实。0 只在确认没有相应成果或核心作用时使用。低档与资料缺失严格区分。H 需要同期独立资料，仍用其单独的百分制标准。可信度 C 与相关性 R 也独立给分。严谨的常规推进可有高 D 而学术增量有限。

例如某研究使用成熟仪器把一个上限延伸到此前未测区间。若两种主要解释都允许这个区间，可以有 I3 等级 4。若有一类重要解释现在与测量结果直接冲突，并已核实关键混淆，I3 可以达到等级 5。两个等级的差别来自改变了哪些可行答案。对于定理、数值计算和数据产品，使用相同的物理判断尺度。""")
    t=t.replace("逐项记录 S、I2、I3、I4、V、D、P 的评分和理由。","逐项记录 S、I2、I3、I4、V、D、P 的证据等级和理由。匿名工作表只交等级时，由后端按第 7.1 节换算。")
    t=t.replace("七项必须全部可评，统一计算","七项必须全部可评。下式中各变量表示换算后的百分制分数，不得把 0 至 6 的等级直接代入。统一计算")
    return t


def draw(work,previous,frame):
    if file_hash(frame)!=json.loads((ROOT/"data/frame.json").read_text())["eligible_sha256"]:
        raise ValueError("Use the frozen frame")
    known=checked(previous)
    prior=[*known,*rows(ROOT/"results/all_papers.csv")]
    ids={r["id"] for r in prior}
    dois={r["doi"] for r in prior}
    pools=defaultdict(list)
    for r in rows(frame):
        if r["year"]=="2022" and r["id"] not in ids and r["doi"] not in dois:
            pools[r["category"],r["journal"]].append(r)
    records=[{k:v for k,v in r.items() if k!="long_form"} for r in known
             if r["split"]=="fit" and r["panel"]=="main"]
    cells=[]
    for panel,g,c,j,n in quota("2023"):
        if panel!="main":continue
        z=sorted(pools[c,j],key=lambda r:h("draw",r["id"]))
        assert len(z)>=n
        cells.append(dict(field=g,category=c,journal=j,available=len(z),n=n))
        for item in z[:n]:
            records.append(dict(blind=h("mask",item["id"])[:12],id=item["id"],year="2022",
                split="holdout",panel=panel,field=g,category=c,journal=j,position=CLASS[j],doi=item["doi"]))
    records.sort(key=lambda r:r["blind"])
    assert len(records)==720
    assert all(len({r[k] for r in records})==720 for k in ("blind","id","doi"))
    assert Counter(r["year"] for r in records)=={"2020":240,"2022":480}
    work.mkdir(exist_ok=True,parents=True)
    DATA.mkdir(exist_ok=True,parents=True)
    write(work/"key.csv",records)
    write(work/"cells.csv",cells)
    write(DATA/"masked.csv",({"blind":r["blind"]} for r in records))
    seal=dict(seed=SEED,key=file_hash(work/"key.csv"),cells=file_hash(work/"cells.csv"),
              mask=file_hash(DATA/"masked.csv"),prompt=file_hash(DRAFT))
    dest=DATA/"draw.json"
    if dest.exists() and json.loads(dest.read_text())!=seal:raise ValueError("Draw changed")
    save(dest,seal)
    print("All 720 handles sealed",seal)


def key(work):
    info=json.loads((DATA/"draw.json").read_text())
    assert file_hash(work/"key.csv")==info["key"]
    assert file_hash(work/"cells.csv")==info["cells"]
    return list(rows(work/"key.csv"))


def prepare_copies(work,previous):
    # Same original PDF bytes for the 240 calibration documents.
    dest=work/"pdf"
    dest.mkdir(exist_ok=True,parents=True)
    for r in key(work):
        if r["split"]!="fit":continue
        for extension in ("txt","pdf","json"):
            name=r["blind"]+"."+extension
            copyfile(previous/"pdf"/name,dest/name)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("step",choices=["prompt","draw","reuse"])
    p.add_argument("--work",type=Path)
    p.add_argument("--original",type=Path)
    p.add_argument("--frame",type=Path)
    a=p.parse_args()
    if a.step=="prompt":
        DRAFT.write_text(document(),encoding="utf8")
        print(DRAFT.name,file_hash(DRAFT))
    if a.step=="draw":draw(a.work,a.original,a.frame)
    if a.step=="reuse":prepare_copies(a.work,a.original)

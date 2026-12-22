"""Render the GitHub figures directly from the published paired reading tables."""
import csv
from collections import defaultdict
from pathlib import Path
from statistics import quantiles

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager, pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "results" / "paired"
OUTPUT = ROOT / "docs" / "figures"
ARMS = {"old": ("原版", "#164780"), "new": ("v2.1", "#684092"),
        "anchor": ("证据分档版", "#AA432B")}
ROUNDS = (("首评", "first-reading.csv"), ("独立重评", "second-reading.csv"))
FEATURED = ["PRL", "PRD", "JHEP", "JCAP", "ApJL", "ApJ", "A&A", "MNRAS"]
FIELDS = ["引力与相对论", "高能理论与现象", "粒子实验与格点", "核物理", "宇宙学",
          "高能天体物理", "星系与恒星", "行星与天文仪器", "凝聚态与材料",
          "量子信息与基础", "原子光学与应用", "统计与流体"]


def load_csv(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def journal_data(name):
    papers = defaultdict(dict)
    for r in load_csv(name):
        if r["panel"] == "main":
            papers[r["blind"]][r["arm"]] = r
    grouped = defaultdict(list)
    for records in papers.values():
        if all(records.get(a, {}).get("q") for a in ARMS):
            for a in ARMS:
                grouped[records[a]["journal"], a].append(float(records[a]["q"]))
    return grouped


def configure():
    available = set(font_manager.fontManager.get_font_names())
    fonts = ["Hiragino Sans GB", "Noto Sans CJK SC", "Microsoft YaHei", "Source Han Sans SC", "Arial Unicode MS"]
    family = next((font for font in fonts if font in available), None)
    if not family:
        raise RuntimeError("Please install a Simplified Chinese sans-serif font.")
    plt.rcParams.update({"font.family": ["DejaVu Sans", family], "font.size": 12,
        "font.weight": "normal", "axes.labelweight": "normal", "axes.edgecolor": "black",
        "axes.linewidth": .8, "axes.labelcolor": "black", "axes.axisbelow": True,
        "text.color": "black", "xtick.color": "black", "ytick.color": "black",
        "axes.facecolor": "white", "figure.facecolor": "white", "axes.grid": True,
        "grid.color": "#dedede", "grid.linewidth": .58, "svg.fonttype": "path",
        "svg.hashsalt": "paired-readme-2023", "mathtext.default": "regular"})


def panels(labels, limits, step, unit, interval):
    fig, axes = plt.subplots(1, 2, sharex=True, sharey=True, figsize=(11.2, 1.23+.49*len(labels)))
    pad = .179 if not interval else .175
    fig.subplots_adjust(left=pad, right=.975, top=1-.115/fig.get_figheight(),
                        bottom=.74/fig.get_figheight(), wspace=.115)
    for (title, _), ax in zip(ROUNDS, axes):
        ax.set_xlim(limits)
        ax.xaxis.set_major_locator(MultipleLocator(step))
        ax.set_yticks(range(len(labels)), labels)
        ax.set_ylim(len(labels)-.39, -1.66)
        ax.set_xlabel(title + "　" + unit, labelpad=7)
        ax.tick_params(length=3.1, direction="in", top=True, right=True, pad=6)
        handles = [Line2D([], [], color=c, marker="o", markersize=5.8, lw=1.9 if interval else 0,
                          label=name) for name,c in ARMS.values()]
        ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5,1), ncol=3,
                  fontsize=10.7, handlelength=1.45 if interval else .8, handletextpad=.5,
                  columnspacing=1.1, borderpad=.43, borderaxespad=.51, fancybox=False,
                  framealpha=1, facecolor="white", edgecolor="#d2d2d2")
    return fig,axes


def save(fig, name):
    OUTPUT.mkdir(exist_ok=True, parents=True)
    dest=OUTPUT/(name+".svg")
    fig.savefig(dest,bbox_inches="tight",pad_inches=.15,metadata={"Date": None})
    dest.write_text("\n".join(line.rstrip() for line in dest.read_text().splitlines())+"\n")
    plt.close(fig)


def journals(groups, names, full=False):
    def label(j):
        x,y=[len(g[j,"old"]) for g in groups]
        return f"{j}  ({x})" if x==y else f"{j}  ({x}/{y})"
    labels=[label(j) for j in names]
    fig,axes=panels(labels, (60,95) if full else (70,90), 5, "初评分 q", True)
    for ax,g in zip(axes,groups):
        for row,j in enumerate(names):
            for offset,(arm,(_,color)) in zip((-.237,0,.237),ARMS.items()):
                q25,mid,q75=quantiles(g[j,arm],n=4,method="inclusive")
                ax.hlines(row+offset,q25,q75,color=color,lw=2.1)
                ax.scatter(mid,row+offset,s=41,color=color,edgecolor="none",zorder=3)
                if q25<ax.get_xlim()[0] or q75>ax.get_xlim()[1]:
                    raise ValueError("Axis range too small")
    save(fig,"paired-all-journals" if full else "paired-journals")


def fields(gaps=False):
    rows={(r["轮次"],r["领域"]):r for r in load_csv("fields.csv")}
    labels=[f+'  ('+rows["首评",f]["篇数"]+')' for f in FIELDS]
    fig,axes=panels(labels, (0,8.5) if gaps else (40,90), 2 if gaps else 10,
                    "中位数差 [分]" if gaps else "两组定位命中率 [%]", False)
    for ax,(title,_) in zip(axes,ROUNDS):
        for i,name in enumerate(FIELDS):
            row=rows[title,name]
            for off,head,(_,color) in zip((-.216,0,.216),("原版","v2.1","分档版"),ARMS.values()):
                x=float(row[head+"分差"]) if gaps else 100*int(row[head+"判对"])/int(row["篇数"])
                ax.scatter(x,i+off,s=43,color=color,edgecolor="none",zorder=3)
    save(fig,"paired-field-gaps" if gaps else "paired-field-hits")


if __name__=="__main__":
    configure()
    data=[journal_data(file) for _,file in ROUNDS]
    journals(data,FEATURED)
    names=sorted({j for j,_ in data[0]},key=lambda j:-quantiles(data[0][j,"old"],method="inclusive")[1])
    journals(data,names,True)
    fields()
    fields(True)

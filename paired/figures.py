"""Paired evidence figures. Only the files derived from the published holdout enter."""
import argparse
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator
from scripts.figures import FONT
from paired.draw import OUT, BATCHES, HERE, engines
from paper_eval.catalog import rows, CLASS

plt.rcParams.update(FONT)
plt.rcParams.update({"font.size":9.6,"axes.axisbelow":True,"lines.solid_capstyle":"round",
                     "pdf.fonttype":42,"svg.fonttype":"path","svg.hashsalt":"paired-review-2026"})
COLORS={"old":"#164780","new":"#684092","anchor":"#a43824","level":"#a43824"}
LABELS={"old":"Original","new":"v2.1","anchor":"Evidence anchors","level":"Evidence levels"}
GROUP={"AB":"#164780","C":"#087668"}
NAMES=["Gravity","High-energy theory","Experiment & lattice","Nuclear","Cosmology","High-energy astro.",
       "Galaxies & stars","Planets & instruments","Condensed matter","Quantum","AMO & applied","Stat. phys. & fluids"]
FIELDS=list(dict.fromkeys(r["field"] for r in rows(HERE/"design.csv")))


def style(ax):
    for side in ax.spines.values():
        side.set_visible(True)
        side.set_color("#000")
        side.set_linewidth(.65)
    ax.grid(True,linewidth=.5,color="#e1e1e1")
    ax.tick_params(which="both",direction="in",top=True,right=True,labelcolor="black")
    ax.tick_params(which="both",axis="y",pad=5)


def save(f,where,base):
    where.mkdir(exist_ok=True,parents=True)
    for e,metadata in (("pdf",dict(CreationDate=None,ModDate=None)),("svg",dict(Date=None))):
        f.savefig(where/(base+"."+e),bbox_inches="tight",pad_inches=.06,metadata=metadata,
                  facecolor="white",edgecolor="none")
    svg=where/(base+".svg")
    svg.write_text("\n".join(t.rstrip() for t in svg.read_text().splitlines())+"\n")
    plt.close(f)


def journals(table,folder,arms=BATCHES):
    values={(r["arm"],r["group"]):r for r in table if r["by"]=="journal"}
    js=sorted({j for _,j in values},key=lambda j:(CLASS[j],j))
    f,panes=plt.subplots(1,3,figsize=(8.1,8.85),sharey=True,sharex=True,
                         layout="constrained")
    low=min(float(r["q25"]) for r in values.values())
    left=max(0,np.floor((low-2)/5)*5)
    right=min(100,np.ceil((max(float(r["q75"]) for r in values.values())+2)/5)*5)
    for ax,arm in zip(panes,arms):
        style(ax)
        for y,j in enumerate(js):
            r=values[arm,j]
            ax.hlines(y,float(r["q25"]),float(r["q75"]),lw=1.9,color=COLORS[arm])
            ax.scatter(float(r["median"]),y,s=22,color=COLORS[arm],zorder=3)
        ax.set_xlim(left-.3,right+.3)
        ax.set_ylim(len(js)-.3,-.7)
        ax.set_yticks(range(len(js)),[f'{j}  ({values["old",j]["n"]})' for j in js],fontsize=8.7)
        ax.xaxis.set_major_locator(MultipleLocator(10 if right-left>30 else 5))
        ax.set_xlabel({"old":r"$q_{\rm original}$","new":r"$q_{\rm v2.1}$",
                       "anchor":r"$q_{\rm anchor}$","level":r"$q_{\rm level}$"}[arm])
    save(f,folder,"journals")


def fields(table,folder,arms=BATCHES):
    v={(r["arm"],r["field"]):r for r in table if r["sample"]=="field"}
    f,axes=plt.subplots(1,2,figsize=(8.2,6.0),sharey=True,layout="constrained")
    for ax,k,title in zip(axes,("gap","within_auc"),(r"$\Delta\,\mathrm{median}(q)$",r"$\mathrm{AUC}$")):
        style(ax)
        ax.axvline(0 if k=="gap" else .5,color="#666",lw=.72)
        for arm,jitter in zip(arms,(-.235,0,.235)):
            for i,field in enumerate(FIELDS):
                r=v[arm,field]
                x=float(r[k])
                lo,hi=float(r[k+"_lo"]),float(r[k+"_hi"])
                ax.hlines(i+jitter,lo,hi,color=COLORS[arm],linewidth=1.09)
                ax.scatter(x,i+jitter,s=15,zorder=3,color=COLORS[arm])
        ax.set_xlabel(title)
        ax.set_yticks(range(len(NAMES)),NAMES,fontsize=8.9)
        ax.set_ylim(len(NAMES)+.45,-.65)
        if k=="within_auc":
            ax.set_xlim(max(0,min(.47,np.floor(10*min(float(r[k+"_lo"]) for r in v.values()))/10-.03)),1.025)
            ax.xaxis.set_major_locator(MultipleLocator(.1))
        else:
            ax.xaxis.set_major_locator(MultipleLocator(5))
    axes[0].legend(handles=[Line2D([0],[0],color=COLORS[k],marker="o",lw=0,markersize=4.6,
                                  label=LABELS[k]) for k in arms],
                   loc="lower center",fontsize=7.8,ncol=3,handletextpad=.15,columnspacing=.48,
                   facecolor="white",frameon=True,edgecolor="#cccccc",fancybox=False)
    save(f,folder,"fields")


def ecdf(papers,folder,arms=BATCHES):
    d=[r for r in papers if r["split"]=="holdout" and r["panel"]=="main" and
       all(r[arm+"_q"]!="" for arm in arms)]
    left=max(0,5*np.floor((min(float(r[arm+"_q"]) for arm in arms for r in d)-1)/5))
    right=min(100,5*np.ceil((max(float(r[arm+"_q"]) for arm in arms for r in d)+1)/5))
    f,aa=plt.subplots(1,3,figsize=(8.25,2.95),sharex=True,sharey=True,layout="constrained")
    for ax,arm in zip(aa,arms):
        style(ax)
        for group in ("AB","C"):
            q=np.sort([float(r[arm+"_q"]) for r in d if r["position"] in group])
            ax.step(np.r_[left,q,right],np.r_[0,np.arange(1,len(q)+1)/len(q),1],where="post",
                    color=GROUP[group],label="A ∪ B" if group=="AB" else "C",lw=1.35)
        ax.set_xlim(left-.1,right+.1)
        ax.set_ylim(-.02,1.02)
        ax.xaxis.set_major_locator(MultipleLocator(10 if right-left<65 else 20))
        ax.set_xlabel({"old":r"$q_{\rm original}$","new":r"$q_{\rm v2.1}$",
                       "anchor":r"$q_{\rm anchor}$","level":r"$q_{\rm level}$"}[arm])
    aa[0].set_ylabel(r"$P(Q\leq q)$")
    aa[0].legend(loc="upper left",fontsize=8.2,facecolor="white",edgecolor="#ccc",fancybox=False)
    save(f,folder,"distributions")


def main(reader,outdir=OUT):
    folder=outdir/"figures"/reader
    def table(n):return [r for r in rows(outdir/(n+".csv")) if r["reader"]==reader]
    journals(table("distribution"),folder)
    fields(table("metrics"),folder)
    ecdf(list(rows(outdir/(reader+"_papers.csv"))),folder)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=OUT)
    a=p.parse_args()
    for reader in engines():main(reader,a.root)

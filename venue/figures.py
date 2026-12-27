"""Rebuild white-background vector figures directly from the frozen trial tables."""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator
from paired.figures import style,save,FIELDS,NAMES
from paper_eval.catalog import ROOT, rows
from levels.design import OUT as LEVEL
from venue import OUT
from venue.freeze import verify

FOLDER=ROOT/"docs/figures"
COLORS={"v22":"#164780","combined":"#684092","level":"#a43824",
        "AB":"#164780","C":"#087668"}
LAB={"v22":"v2.2","combined":"Combined","level":"Levels"}
METHODS=("v22","combined")
plt.rcParams.update({"svg.hashsalt":"physics-venue-v23-2026", "font.weight":"normal",
       "font.family":"DejaVu Sans","text.color":"black","axes.labelcolor":"black",
       "axes.labelweight":"normal","legend.framealpha":1.0,"legend.fancybox":False,
       "legend.edgecolor":"#d6d6d6","legend.facecolor":"white","legend.labelcolor":"black",
       "legend.fontsize":9.0,"mathtext.fontset":"dejavusans","font.size":10})


def key(ax,loc="lower right",cols=2):
    items=[Line2D([0],[0],marker="o",lw=0,markersize=5.5,label=LAB[m],color=COLORS[m]) for m in METHODS]
    legend=ax.legend(handles=items,loc=loc,ncol=cols,handletextpad=.18,columnspacing=.6,borderpad=.36)
    legend.get_frame().set_linewidth(.65)


def fields(folder=FOLDER):
    selected={(r["field"],r["method"]):r for r in rows(OUT/"metrics.csv")
              if r["sample"] in ("rated","field") and r["method"] in METHODS}
    fields=["全部",*FIELDS]
    names=["All",*NAMES]
    y=np.arange(len(fields))
    f,aa=plt.subplots(1,2,figsize=(8.42,5.66),sharey=True,layout="constrained")
    for ax,k,label in zip(aa,("accuracy","top1"),("Group accuracy [%]","First-choice accuracy [%]")):
        style(ax)
        for method,offset in zip(METHODS,(-.14,.14)):
            a=np.array([[float(selected[t,method][k+s])*100 for t in fields] for s in ("_lo","","_hi")])
            ax.hlines(y+offset,a[0],a[2],color=COLORS[method],lw=1.35)
            ax.scatter(a[1],y+offset,color=COLORS[method],s=22,zorder=3,edgecolors="none")
        ax.set_yticks(y,[f"{name}  ({selected[g,'v22']['n']})" for name,g in zip(names,fields)],fontsize=9)
        ax.set(xlim=(-2,102),ylim=(len(fields)+.60,-.63),xlabel=label)
        ax.xaxis.set_major_locator(MultipleLocator(20))
        ax.tick_params(labelsize=9)
        key(ax)
    save(f,folder,"venue-fields")


def scale(folder=FOLDER):
    papers=list(rows(OUT/"papers.csv"))
    other={r["blind"]:r for r in rows(LEVEL/"papers.csv") if r["split"]=="holdout"}
    group=[r for r in papers if r["q"] and other[r["blind"]]["level_q"]]
    js=["PRL","PRD","JHEP","JCAP","ApJL","ApJ","A&A","MNRAS"]
    vals={j:[r for r in group if r["journal"]==j] for j in js}
    f,aa=plt.subplots(1,3,figsize=(8.45,3.34),sharex=True,sharey=True,layout="constrained")
    for ax,arm,label in zip(aa,("v22","level","combined"),
            (r"$q_{\mathrm{v2.2}}$",r"$q_{\mathrm{level}}$",r"$J_{\mathrm{combined}}$")):
        style(ax)
        for i,j in enumerate(js):
            subset=vals[j]
            if arm=="v22":x=[float(r["q"]) for r in subset]
            if arm=="level":x=[float(other[r["blind"]]["level_q"]) for r in subset]
            if arm=="combined":x=[100*float(r["combined_p_AB"]) for r in subset]
            lo,mid,hi=np.quantile(x,[.25,.50,.75])
            ax.hlines(i,lo,hi,lw=1.9,color=COLORS[arm])
            ax.scatter([mid],[i],s=25,color=COLORS[arm],edgecolors="none",zorder=3)
        ax.set_yticks(range(len(js)),[f"{j}  ({len(vals[j])})" for j in js],fontsize=9.1)
        ax.set(ylim=(len(js)-.39,-.61),xlim=(-2,102),xlabel=label)
        ax.xaxis.set_major_locator(MultipleLocator(20))
        ax.tick_params(labelsize=9.1)
    save(f,folder,"venue-separation")


def probabilities(folder=FOLDER):
    cal=list(rows(OUT/"calibration.csv"))
    sel=list(rows(OUT/"selective.csv"))
    f,aa=plt.subplots(1,2,figsize=(8.42,3.8),layout="constrained")
    for ax in aa:
        style(ax)
        ax.set_xlim(-2,102);ax.set_ylim(-2,102)
        for axis in (ax.xaxis,ax.yaxis):axis.set_major_locator(MultipleLocator(20))
        ax.tick_params(labelsize=9)
    aa[0].set(xlabel="Mean predicted probability [%]",ylabel="Observed A or B [%]")
    aa[1].set(xlabel="Coverage [%]",ylabel="Group accuracy [%]")
    aa[0].plot([0,100],[0,100],color="#929292",lw=.85,zorder=1)
    for m in METHODS:
        for ax,data,a,b,lower,upper,den in (
             (aa[0],cal,"p_mean","observed","observed_lo","observed_hi","n"),
             (aa[1],sel,"coverage","precision","lo","hi","answered")):
            lines=[v for v in data if v["method"]==m and int(v[den])>0]
            x,y,lo,hi=[[100*float(v[k]) for v in lines] for k in (a,b,lower,upper)]
            ax.vlines(x,lo,hi,color=COLORS[m],lw=1.12)
            ax.scatter(x,y,color=COLORS[m],s=29,edgecolors="white",linewidths=.35,zorder=3)
    key(aa[0],cols=1);key(aa[1],cols=1)
    save(f,folder,"venue-reliability")


if __name__=="__main__":
    verify()
    fields()
    scale()
    probabilities()

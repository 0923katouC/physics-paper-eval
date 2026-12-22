"""White-background vector plots. Figure descriptions belong in the report."""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator
from paper_eval.catalog import CLASS, RESULTS, rows

COLORS={"A":"#8e3c2b","B":"#184b86","C":"#087668"}
FONT={"font.family":"DejaVu Sans","font.weight":"normal","font.size":10,
      "axes.labelweight":"normal","axes.edgecolor":"black","axes.linewidth":.68,
      "text.color":"black","axes.labelcolor":"black","xtick.color":"black",
      "ytick.color":"black","axes.grid":True,"axes.axisbelow":True,
      "grid.linewidth":.48,"grid.color":"#dedede","pdf.fonttype":42,
      "svg.fonttype":"path","svg.hashsalt":"physics-paper-eval",
      "figure.facecolor":"white","axes.facecolor":"white","legend.framealpha":1}
plt.rcParams.update(FONT)


def save(fig,key):
    path=RESULTS/"figures"
    path.mkdir(exist_ok=True)
    for ext,meta in [("pdf",{"CreationDate":None,"ModDate":None}),("svg",{"Date":None})]:
        fig.savefig(path/f"{key}.{ext}",metadata=meta,bbox_inches="tight",pad_inches=.07)
    svg=path/f"{key}.svg"
    svg.write_text("\n".join(s.rstrip() for s in svg.read_text().splitlines())+"\n")
    plt.close(fig)


def quartiles():
    data=[r for r in rows(RESULTS/"distributions.csv")
          if r["sample"]=="test" and r["by"]=="journal" and int(r["n"])>0]
    data.sort(key=lambda r:(CLASS[r["group"]],-float(r["median"]),r["group"]))
    fig,ax=plt.subplots(figsize=(7.0,9))
    for y,r in enumerate(data):
        color=COLORS[CLASS[r["group"]]]
        ax.hlines(y,float(r["q25"]),float(r["q75"]),color=color,lw=2.15)
        ax.scatter([float(r["median"])],[y],s=28,color=color,zorder=3)
    ax.set_yticks(range(len(data)),[f'{r["group"]}  ({r["n"]})' for r in data])
    ax.set_ylim(len(data)-.25,-.75)
    ax.set_xlim(5*np.floor(min(float(r["q25"]) for r in data)/5)-1,
                min(100,5*np.ceil(max(float(r["q75"]) for r in data)/5)+1))
    ax.xaxis.set_major_locator(MultipleLocator(5))
    ax.set_xlabel(r"$q$")
    ax.tick_params(axis="y",length=3,labelsize=9)
    ax.tick_params(top=True,right=True,direction="in")
    save(fig,"journals")


def discrimination():
    a=[r for r in rows(RESULTS/"cases.csv") if r["q"] and r["split"]=="test"]
    fig,axs=plt.subplots(1,2,figsize=(8.5,3.45),layout="constrained")
    ax=axs[0]
    for group in ("A","B","C"):
        x=np.sort([float(r["q"]) for r in a if r["position"]==group])
        if len(x):
            ax.step(np.r_[x[0],x],np.arange(len(x)+1)/len(x),where="post",label=group,lw=1.6,
                    color=COLORS[group])
    ax.set(xlabel=r"$q$",ylabel=r"$P(Q_{\mathrm{excerpt}}\leq q)$",ylim=(-.025,1.025))
    ax.legend(loc="upper left",edgecolor="#cecece",fancybox=False)
    ax=axs[1]
    a=[r for r in rows(RESULTS/"verified_bins.csv") if r["axis"]=="p" and int(r["n"])>0]
    ax.plot([0,1],[0,1],color="#919191",lw=1)
    for g,label,color,marker in (("test","Stratified",COLORS["B"],"o"),("inside","Open, in list",COLORS["A"],"s")):
        sub=[r for r in a if r["sample"]==g]
        if not sub:
            continue
        y=np.array([float(r["rate"]) for r in sub])
        err=np.maximum(0,np.array([y-np.array([float(r["ci_lo"]) for r in sub]),
                                   np.array([float(r["ci_hi"]) for r in sub])-y]))
        ax.errorbar([float(r["mean_probability"]) for r in sub],y,yerr=err,fmt=marker,
                    color=color,markersize=4.3,lw=1.1,capsize=3,label=label)
    ax.set(xlabel=r"$P_{\mathrm{model}}(\mathrm{A}\cup\mathrm{B})$",
           ylabel=r"$P_{\mathrm{observed}}(\mathrm{A}\cup\mathrm{B})$",
           xlim=(-.025,1.025),ylim=(-.025,1.025))
    ax.legend(loc="lower right",edgecolor="#cecece",fancybox=False,fontsize=9)
    for ax in axs:ax.tick_params(top=True,right=True,direction="in")
    save(fig,"diagnostics")


if __name__=="__main__":
    quartiles()
    discrimination()

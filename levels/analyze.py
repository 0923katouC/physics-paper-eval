"""Test score separation and predictive losses for the held-out 2022 papers."""
from collections import Counter,defaultdict
from itertools import combinations
import json
import numpy as np

from paper_eval.catalog import CLASS,rows,write
from paper_eval.score import LEAVES
from paper_eval.model import rank
from paired.analyze import bucket,eligible,TARGETS
from paired.diagnostics import summary
from paired.statistics import comparisons,spread
from paired.journals import matched
from levels.design import ARMS,DATA,OUT
from levels.lock import verify,q


def read():
    verify()
    test=list(rows(DATA/"outcomes.csv"))
    train=list(rows(DATA/"training.csv"))
    pred={u["blind"]:u for u in json.loads((OUT/"predictions.json").read_text())}
    items={(r["blind"],r["arm"]):r for r in rows(DATA/"ratings.csv")}
    registry={r["blind"]:r for r in rows(DATA/"registration.csv")}
    fixes=DATA/"errata.csv"
    if fixes.is_file():
        for r in rows(fixes):
            entry=items[r["code"],r["arm"]]
            assert entry["evidence"]==r["before"]
            entry["evidence"]=r["after"]
    assert len(test)==len(pred)==480 and len(train)==240
    assert len(items)==2160 and len(registry)==720
    assert all(r["year"]=="2022" for r in test)
    rec=[]
    for r in train+test:
        b=r["blind"]
        m={a:items[b,a] for a in ARMS}
        label=registry[b]
        flags=any(x["flag"] for x in m.values())
        out=dict(r,evidence=m,audit=label,flagged=flags,strict=not flags and label["source_clean"]=="1")
        if b in pred:
            out.update(pred[b])
            for a in ARMS:
                assert out["models"][a]["q"]==q(m[a])
                assert abs(sum(out["models"][a]["prob"].values())-1)<1e-10
        else:
            out["models"]={a:dict(q=q(t)) for a,t in m.items()}
        rec.append(out)
    return rec


def one_paper(r):
    entry={k:r[k] for k in ("blind","id","year","split","field","panel","category","position","journal","doi")}
    entry.update(registered=r["audit"]["registered"],verified_doi=r["audit"]["corrected_doi"],
          v1=r["audit"]["v1"],online=r["audit"]["online"],page1=r["audit"]["page1"],clean=int(r["strict"]),
          v1_url="https://arxiv.org/pdf/"+r["id"]+"v1",doi_url="https://doi.org/"+r["audit"]["corrected_doi"])
    for arm in ARMS:
        ev=r["evidence"][arm]
        m=r["models"][arm]
        for k in ("task",*LEAVES,"pages","flag","evidence"):
            entry[arm+"_"+k]=ev[k]
        entry[arm+"_q"]=m["q"]
        entry[arm+"_page_url"]=entry["v1_url"]+"#page="+ev["pages"].split(",")[0] if ev["pages"] else ""
        entry[arm+"_p_AB"]=m.get("p")
        entry[arm+"_right"]=int((m["p"]>=.5)==(r["position"]!="C")) if "p" in m else ""
        first=rank(m["prob"],1)[0] if "p" in m else ""
        entry[arm+"_first"]=first
        entry[arm+"_first_p"]=m["prob"][first] if first else None
    entry["grades"]=r["evidence"]["level"]["levels"]
    return entry


def matched_venues(part,store):
    names=sorted({r["journal"] for r in part},key=lambda j:(CLASS[j],j))
    from paired.journals import FOCUS
    packets=[one_paper(r) for r in part]
    for j,k in combinations(names,2):
        if (k,j) in FOCUS:j,k=k,j
        st,ct=matched(packets,j,k,"level_test",arms=ARMS)
        store["journal_pairs"]+=st
        store["journal_pair_deltas"]+=ct


def summarize(records,root=OUT):
    test=[r for r in records if r["split"]=="holdout"]
    assert len(test)==480
    full=eligible(test,ARMS)
    store=defaultdict(list)
    store["papers"]=[one_paper(r) for r in records]
    versions=(*ARMS,*(a+"_learned" for a in ARMS))
    def compare(tag,field,part,algs,raw=True):
        if len({r["position"]=="C" for r in part})<2:return
        desc=dict(reader="level_test",sample=tag,field=field)
        v,d,_=comparisons(part,desc,TARGETS,algs,raw=raw)
        store["metrics"]+=v
        store["contrasts"]+=d
    compare("old_level","全部",eligible(test,("old","level")),("old","level"))
    compare("old_new","全部",eligible(test,("old","new")),("old","new"))
    compare("common","全部",full,versions)
    compare("all","全部",test,ARMS,False)
    compare("early","全部",[r for r in full if r["strict"]],ARMS)
    compare("unflagged","全部",[r for r in full if not r["flagged"]],ARMS)
    compare("only_B_C","全部",[r for r in full if r["position"]!="A"],ARMS)
    for field,part in bucket(full,"field").items():
        compare("field",field,part,ARMS)
    for a in ARMS:
        for phase,part in bucket(records,"split").items():
            scored=eligible(part,[a])
            store["coverage"].append(dict(arm=a,split=phase,n=len(part),scored=len(scored),
                abstained=len(part)-len(scored),recognized=sum(r["evidence"][a]["flag"]=="R" for r in part),
                leak=sum(r["evidence"][a]["flag"]=="L" for r in part)))
        d=defaultdict(list)
        for r in full:d[r["journal"]].append(r["models"][a]["q"])
        for key,m in summary(d).items():
            store["concentration"].append(dict(arm=a,unit=key,**m))
        for column in ("position","journal","category","field"):
            for fid,sub in bucket(full,column).items():
                q0=[r["models"][a]["q"] for r in sub]
                means={k:np.mean([int(r["evidence"][a][k]) for r in sub]) for k in LEAVES}
                out=dict(arm=a,by=column,group=fid,n=len(sub),
                    q25=np.quantile(q0,.25),q75=np.quantile(q0,.75),mean=np.mean(q0),**spread(q0),**means)
                store["distribution"].append(out)
        for k in (*LEAVES,"q"):
            group=Counter()
            for r in full:
                x=r["models"][a]["q"] if k=="q" else int(r["evidence"][a][k])
                group["C" if r["position"]=="C" else "AB",x]+=1
            sets={g:{x:n for (h,x),n in group.items() if h==g} for g in ("AB","C")}
            x=[v for v,n in sets["AB"].items() for _ in range(n)]
            y=[v for v,n in sets["C"].items() for _ in range(n)]
            store["components"].append(dict(arm=a,item=k,mean_AB=np.mean(x),mean_C=np.mean(y),
                    mean_gap=np.mean(x)-np.mean(y),sd=np.std(x+y,ddof=1),unique=len(set(x+y))))
        tally=Counter()
        for cat,part in bucket(full,"category").items():
            u=[r["models"][a]["q"] for r in part if r["position"]!="C"]
            v=[r["models"][a]["q"] for r in part if r["position"]=="C"]
            tally.update("higher" if x>y else "tie" if x==y else "lower" for x in u for y in v)
        store["ties"].append(dict(arm=a,pairs=sum(tally.values()),higher=tally["higher"],ties=tally["tie"],
                    lower=tally["lower"],rate=tally["tie"]/sum(tally.values())))
    decision=next(r for r in store["contrasts"] if r["sample"]=="old_level")
    mark=next(r for r in store["metrics"] if r["sample"]=="old_level" and r["arm"]=="level")
    store["criteria"].append(dict(n=mark["n"],gap=mark["gap"],delta=decision["gap"],
        separation=int(mark["gap"]>=10 and decision["gap"]>0 and decision["gap_lo"]>0),
        predictive=int(decision["within_auc_lo"]>0 and decision["loss_hi"]<0),
        within_tolerance=int(decision["within_auc_lo"]>-.03 and decision["loss_hi"]<.03)))
    matched_venues(full,store)
    for name,data in store.items():
        keys=list(dict.fromkeys(k for row in data for k in row))
        write(root/(name+".csv"),data,keys)
    return store


if __name__=="__main__":
    values=summarize(read())
    print(values["criteria"])
    print("Published",[(k,len(v)) for k,v in values.items()])

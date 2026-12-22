"""Summaries of paired blind tests. Run after prediction lock and the registration audit."""
from __future__ import annotations
from collections import Counter, defaultdict
from itertools import combinations
import json
import math
import numpy as np

from paired.draw import TABLE,OUT,BATCHES,SAME,quota,engines
from paired.model import VARIANTS,inputs
from paired.statistics import (auc,bootstrap,comparisons,interval,spread,within_effects,
                               row_with_intervals, wilson)
from paired.freeze import verify
from paper_eval.catalog import rows,write
from paper_eval.score import LEAVES
from paper_eval.model import rank

READERS=engines()
STUDY=(*VARIANTS,*(k+"_learned" for k in BATCHES))
TARGETS=Counter()
for panel,field,c,j,n in quota("2023"):
    if panel=="main":
        TARGETS[c]+=n


def bucket(a,field):
    d=defaultdict(list)
    for r in a:d[r[field]].append(r)
    return dict(sorted(d.items()))


def export(name,records):
    assert records
    keys=list(dict.fromkeys(k for r in records for k in r))
    write(OUT/name,records,keys)


def read(engine):
    verify(engine)
    label=list(rows(TABLE/"outcomes.csv"))
    train=list(rows(TABLE/"training.csv"))
    pairs=list(rows(TABLE/(engine+"_ratings.csv")))
    grades={(r["code"],r["arm"]):r for r in pairs}
    pred={r["blind"]:r for r in json.loads((OUT/engine/"predictions.json").read_text())}
    registration={r["blind"]:r for r in rows(TABLE/"registration.csv")}
    assert len(pred)==624 and len(grades)==2880
    assert len(registration)==len(train+label)==936
    assert all(len({r[k] for r in train+label})==936 for k in ("id","doi","blind"))
    assert all(r["year"]=="2023" and r["split"]=="holdout" for r in label)
    errata=TABLE/"errata.csv"
    if errata.exists():
        for correction in rows(errata):
            if correction["reader"]!=engine:continue
            row=grades[correction["code"],correction["arm"]]
            assert row["evidence"]==correction["before"] and row["order"]==correction["order"]
            row["evidence"]=correction["after"]
    a=[]
    for r in train+label:
        b=r["blind"]
        evidence={j:grades[b,j] for j in BATCHES}
        flags=any(q["flag"] for q in evidence.values())
        entry=dict(**r,audit=registration[b],evidence=evidence,flagged=flags,
                   strict=(not flags and registration[b]["source_clean"]=="1"))
        if b in pred:
            entry.update(pred[b])
            for name,(arm,v) in VARIANTS.items():
                item=entry["models"][name]
                assert item["q"]==inputs(evidence[arm],v)["q"]
                assert abs(sum(item["prob"].values())-1)<1e-10
                assert r["journal"] in item["prob"]
        else:
            entry["models"]={arm:dict(q=inputs(evidence[x],v)["q"]) for arm,(x,v) in VARIANTS.items()}
        if r["long_form"]=="1":
            entry["long_evidence"]={j:grades[b+"-long",j] for j in BATCHES}
        a.append(entry)
    return a


def eligible(a,arms=BATCHES):
    return [r for r in a if all(r["models"][arm]["q"] is not None for arm in arms)]


def paper_record(r):
    audit=r["audit"]
    record={k:r[k] for k in ("blind","id","split","year","panel","field","category","journal","position","doi")}
    record.update(verified_doi=audit["corrected_doi"],registered=audit["registered"],
                  v1=audit["v1"],online=audit["online"],page1=audit["page1"],clean=int(r["strict"]),
                  v1_url=f'https://arxiv.org/pdf/{r["id"]}v1',doi_url="https://doi.org/"+audit["corrected_doi"])
    for a in BATCHES:
        detail=r["evidence"][a]
        for k in ("task",*LEAVES,"pages","flag","evidence"):
            record[a+"_"+k]=detail[k]
        if detail["pages"]:
            record[a+"_page_url"]=record["v1_url"]+"#page="+detail["pages"].split(",")[0]
        else:record[a+"_page_url"]=""
        item=r["models"][a]
        record[a+"_q"]=item["q"]
        if "prob" in item:
            j=rank(item["prob"],1)[0]
            record[a+"_p_AB"]=item.get("p")
            record[a+"_right"]=int((item["p"]>=.5)==(r["position"]!="C")) if "p" in item else None
            record[a+"_first"]=j
            record[a+"_first_p"]=item["prob"][j]
            record[a+"_exact"]=int(j==r["journal"])
        else:
            for k in ("p_AB","right","first","first_p","exact"):record[a+"_"+k]=""
    if "topic" in r:
        j=rank(r["topic"],1)[0]
        record["topic_first"]=j
        record["topic_hit"]=int(j==r["journal"])
    return record


def group_performance(a,engine,store):
    m=[r for r in a if r["split"]=="holdout" and r["panel"]=="main"]
    assert len(m)==480
    full=eligible(m)
    for sample,part,arms,raw in [
            ("old_new",eligible(m,("old","new")),("old","new","old_rescored","new_rescored"),True),
            ("old_anchor",eligible(m,("old","anchor")),("old","anchor"),True),
            ("common",full,STUDY,True), ("all",m,BATCHES,False),
            ("unflagged",[r for r in full if not r["flagged"]],BATCHES,True),
            ("early",[r for r in full if r["strict"]],BATCHES,True),
            ("only_B_C",[r for r in full if r["position"]!="A"],BATCHES,True)]:
        if len({r["position"]=="C" for r in part})<2:continue
        info=dict(reader=engine,sample=sample,field="全部")
        probes,delta,series=comparisons(part,info,TARGETS,arms,raw=raw)
        store["metrics"]+=probes
        store["contrasts"]+=delta
        if sample=="old_new":
            store["decomposition"]+=within_effects(series,dict(**info,n=len(part)))
            names=("old_rescored","new_rescored")
            comp=[]
            for r in part:
                x=r["models"]
                q=[x[n]["q"] for n in ("old","new",*names)]
                total=q[1]-q[0]
                weight=.5*((q[2]-q[0])+(q[1]-q[3]))
                comp.append([total,weight,total-weight])
            for src,u in zip(("whole","weight","rating"),np.asarray(comp).T):
                store["changes"].append(dict(reader=engine,type=src,n=len(u),mean=u.mean(),
                                       median=np.median(u),mad=np.median(abs(u)),mae=abs(u).mean(),
                                       p90=np.quantile(abs(u),.9),increases=sum(u>1e-9),decreases=sum(u< -1e-9)))
    for name,part in bucket(m,"field").items():
        for kind,x,vers in (("field",eligible(part),BATCHES),
                            ("field_AB",eligible(part,("old","new")),("old","new"))):
            if len({r["position"]=="C" for r in x})<2:continue
            info=dict(reader=engine,sample=kind,field=name)
            st,ct,_=comparisons(x,info,TARGETS,vers)
            store["metrics"]+=st
            store["contrasts"]+=ct
    for a1 in BATCHES:
        for split,sub in bucket(a,"split").items():
            for panel,batch in bucket(sub,"panel").items():
                good=eligible(batch,[a1])
                store["coverage"].append(dict(reader=engine,arm=a1,split=split,panel=panel,n=len(batch),
                    scored=len(good),abstain=len(batch)-len(good),
                    R=sum(r["evidence"][a1]["flag"]=="R" for r in batch),
                    L=sum(r["evidence"][a1]["flag"]=="L" for r in batch)))
        for block in ("position","journal","category","field"):
            for k,part in bucket(full,block).items():
                q=np.array([r["models"][a1]["q"] for r in part])
                p=np.array([r["models"][a1]["p"] for r in part])
                y=np.array([r["position"]!="C" for r in part])
                points=np.array([[int(r["evidence"][a1][s]) for s in LEAVES] for r in part])
                share=dict(reader=engine,arm=a1,by=block,group=k,n=len(part),
                           q25=np.quantile(q,.25),q75=np.quantile(q,.75),**spread(q),mean=q.mean(),
                           cpos=p.mean(),correct=int(((p>=.5)==y).sum()))
                store["distribution"].append(dict(**share,**dict(zip(LEAVES,points.mean(axis=0)))))
        # Keep the spread of the raw and monotone presentation scales separate.
        q=np.array([r["models"][a1]["q"] for r in full])
        y=np.array([r["position"]!="C" for r in full])
        prob=np.array([r["models"][a1]["p"] for r in full])
        for tag,x in [("q",q),("p_times_100",prob*100)]:
            store["scale"].append(dict(reader=engine,arm=a1,scale=tag,n=len(x),
                 gap=float(np.median(x[y])-np.median(x[~y])),**spread(x),
                 auc=auc(y,x,np.ones((1,len(x)),int))[0]))
        for v,ticks in (("q",[0,50,60,65,70,75,80,85,90,95,101]),("p",[0,.2,.4,.6,.8,1.001])):
            for lo,hi in zip(ticks,ticks[1:]):
                x=q if v=="q" else prob
                ix=(x>=lo)&(x<hi)
                if not ix.any():continue
                n=int(ix.sum())
                k=int(y[ix].sum())
                l,h=wilson(k,n)
                store["bins"].append(dict(reader=engine,arm=a1,axis=v,lo=lo,hi=hi,n=n,
                         count_AB=k,actual=k/n,expected=prob[ix].mean(),wilson_lo=l,wilson_hi=h))


def long_results(a,engine,store):
    selected=[r for r in a if r["long_form"]=="1"]
    for arm in BATCHES:
        for r in selected:
            item=r["models"][arm]
            v,w=item["q"],item["long"]["q"]
            info=r["long_evidence"][arm]
            keep=v is not None and w is not None
            store["long"].append(dict(reader=engine,arm=arm,field=r["field"],category=r["category"],
                id=r["id"],journal=r["journal"],position=r["position"],short=v,long=w,
                change=w-v if keep else None,
                short_hit=int((item["p"]>=.5)==(r["position"]!="C")) if keep else None,
                long_hit=int((item["long"]["p"]>=.5)==(r["position"]!="C")) if keep else None,
                short_pages=r["evidence"][arm]["pages"],long_pages=info["pages"],
                short_note=r["evidence"][arm]["evidence"],long_note=info["evidence"]))


def same_tier(a,engine,store):
    all3=[r for r in a if r["split"]=="holdout" and r["panel"]=="scope"]
    assert len(all3)==144
    keep=eligible(all3)
    for tag,part in [("all",keep),*bucket(keep,"field").items(), *bucket(keep,"category").items()]:
        w=bootstrap([(r["category"],r["journal"]) for r in part])
        series={}
        for arm in (*BATCHES,"topic"):
            probs=[r["topic"] if arm=="topic" else r["models"][arm]["prob"] for r in part]
            hit=np.array([rank(p,1)[0]==r["journal"] for p,r in zip(probs,part)])
            loss=np.array([-math.log(max(p[r["journal"]],1e-15)) for p,r in zip(probs,part)])
            vals=dict(accuracy=w@hit.astype(float)/len(part),loss=w@loss/len(part))
            series[arm]=vals
            line=row_with_intervals(dict(reader=engine,group=tag,arm=arm,n=len(part),correct=int(hit.sum())),vals)
            line["accuracy_lo"],line["accuracy_hi"]=wilson(hit.sum(),len(part))
            store["scope"].append(line)
        for arm,base in (("new","old"),("anchor","old"),("topic","old"),("topic","new"),("topic","anchor")):
            store["scope_contrasts"].append(row_with_intervals(
                dict(reader=engine,group=tag,arm=arm,reference=base,n=len(part)),
                {k:series[arm][k]-series[base][k] for k in series[base]}))
    for name,part in bucket(keep,"field").items():
        for j,k in combinations(SAME[part[0]["category"]],2):
            sub=[r for r in part if r["journal"] in (j,k)]
            w=bootstrap([(r["category"],r["journal"]) for r in sub])
            y=np.array([r["journal"]==j for r in sub])
            for arm in BATCHES:
                x=np.array([r["models"][arm]["q"] for r in sub])
                if len(set(y))<2:continue
                v=auc(y,x,w)
                lo,hi=interval(v[1:])
                store["scope_pairs"].append(dict(reader=engine,group=name,pair=j+"/"+k,arm=arm,n=len(sub),
                    first_n=int(y.sum()),second_n=int((~y).sum()),first_median=np.median(x[y]),
                    second_median=np.median(x[~y]),auc=v[0],lo=lo,hi=hi))


def jointly(both,store):
    index={k:{r["blind"]:r for r in records if r["split"]=="holdout" and r["panel"]=="main"}
           for k,records in both.items()}
    keys=sorted(set.intersection(*(set(k) for k in index.values())))
    keep=[k for k in keys if all(all(s[k]["models"][a]["q"] is not None for a in BATCHES)
                               for s in index.values())]
    for arm in BATCHES:
        x,y=[np.asarray([index[v][k]["models"][arm]["q"] for k in keep]) for v in READERS]
        pa,pb=[np.asarray([index[v][k]["models"][arm]["p"] for k in keep]) for v in READERS]
        store["cross_reader"].append(dict(arm=arm,n=len(x),correlation=np.corrcoef(x,y)[0,1],
                          mae=np.mean(abs(y-x)),median_abs=np.median(abs(y-x)),
                          classification_agreement=np.mean((pa>=.5)==(pb>=.5))))
    for engine in READERS:
        common=[index[engine][k] for k in keep]
        out,delta,_=comparisons(common,dict(reader=engine,sample="both_readers",field="全部"),TARGETS,BATCHES)
        store["metrics"]+=out
        store["contrasts"]+=delta


def summarize(both,publish=True):
    tables=defaultdict(list)
    for engine,rec in both.items():
        group_performance(rec,engine,tables)
        long_results(rec,engine,tables)
        same_tier(rec,engine,tables)
        tables[engine+"_papers"]=[paper_record(r) for r in rec]
    if len(both)==2:jointly(both,tables)
    if publish:
        for name,data in tables.items():
            export(name+".csv",data)
    return tables


if __name__=="__main__":
    tables=summarize({e:read(e) for e in READERS})
    print("Rows", {k:len(v) for k,v in tables.items()})
    for r in tables["metrics"]:
        if r["sample"]=="common" and r["arm"] in BATCHES:
            print(r["reader"],r["arm"],r["n"],"AUC",round(r["within_auc"],4),"gap",round(r["gap"],2),
                  "correct",r["correct"],"log loss",round(r["loss"],5))

"""Held-out diagnostics. Depends only on public, frozen tables and NumPy."""
from collections import Counter, defaultdict
from math import sqrt,log
import json
import statistics as st
import numpy as np
from paper_eval.catalog import CLASS, JOURNALS, DATA, RESULTS, rows, write
from paper_eval.model import (ARMS, BLOCKS, add_scores, adjusted, class_prob, rank,
                              priors, PAIRS)
from scripts.lock import lock

B=2000
SEED=20261222
BINS=[(0,70),(70,75),(75,80),(80,85),(85,90),(90,101),(78,82)]


def collect():
    ratings={r["blind"]:r for r in rows(DATA/"ratings.csv")}
    p={r["blind"]:r for r in map(json.loads,(RESULTS/"predictions.jsonl").read_text().splitlines())}
    audit={r["blind"]:r for r in rows(DATA/"crossref.csv")} if (DATA/"crossref.csv").exists() else {}
    model=json.loads((RESULTS/"fit.json").read_text())
    sample=[]
    for r in [*rows(DATA/"train.csv"),*rows(DATA/"outcomes.csv")]:
        b=r["blind"]
        rec={**r, **ratings[b], **audit.get(b,{}), "class":CLASS[r["journal"]]}
        if rec["S"]:
            rec=add_scores(rec)
            for k,v in (("norm","q2"),("old_norm","q1")):
                rec[k]=adjusted(rec[v],r["field"],model["ll"][k]["offsets"])
        if b in p:
            q=p[b]
            assert r["category"]==q["category"] and rec.get("norm")==q["q_adj"]
            rec.update(probs=q["probs"],pairs=q["pairs"])
        sample.append(rec)
    return sample


def wilson(k,n):
    if not n:
        return (None,None)
    z=1.95996398454
    mean=(k+z*z/2)/(n+z*z)
    half=z*sqrt(k*(n-k)/n+z*z/4)/(n+z*z)
    return max(0,mean-half), min(1,mean+half)


def ci(v):
    return np.nanquantile(v,[.025,.975]).tolist()


def grouped(a,key):
    out=defaultdict(list)
    for r in a:
        out[key(r)].append(r)
    return dict(sorted(out.items()))


def resample(a):
    """Rows are bootstrap counts; the first row represents the point estimate."""
    rng=np.random.default_rng(SEED)
    rs=np.ones((B+1,len(a)),dtype=np.int32)
    for g in sorted(set(r["stratum"] for r in a)):
        ix=[i for i,r in enumerate(a) if r["stratum"]==g]
        rs[1:,ix]=rng.multinomial(len(ix),np.ones(len(ix))/len(ix),size=B)
    return rs


def auc_series(y,x,rs):
    y=np.asarray(y,dtype=bool)
    _,ix=np.unique(x,return_inverse=True)
    pos=np.zeros((len(rs),ix.max()+1))
    neg=np.zeros_like(pos)
    for i,k in enumerate(ix):
        (pos if y[i] else neg)[:,k]+=rs[:,i]
    den=pos.sum(axis=1)*neg.sum(axis=1)
    numerator=(pos*(np.cumsum(neg,axis=1)-0.5*neg)).sum(axis=1)
    return np.divide(numerator,den,out=np.full(len(rs),np.nan),where=den>0)


def auc_one(y,x):
    return auc_series(y,x,np.ones((1,len(x))))[0] if len(set(y))>1 else None


def prob_metrics(a,tag):
    out=[]
    y=np.array([r["class"]!="C" for r in a],dtype=int)
    rs=resample(a)
    ll={}
    for arm in ARMS:
        pr=[r["probs"][arm] for r in a]
        cls=[class_prob(p) for p in pr]
        v=np.array([1-p["C"] for p in cls])
        au=auc_series(y,v,rs)
        loss=-np.log(np.clip(np.where(y,v,1-v),1e-15,1))
        ll[arm]=loss
        pred=(v>=.5).astype(int)
        hits=int((pred==y).sum())
        target=[r["class"] for r in a]
        pred3=[rank(p,1)[0] for p in cls]
        n3=sum(a1==a2 for a1,a2 in zip(pred3,target))
        alt=ranked_hits(a,arm)
        out.append(dict(sample=tag,model=arm,n=len(a),positive=int(y.sum()),auc=au[0],
                        auc_lo=ci(au)[0],auc_hi=ci(au)[1],logloss=loss.mean(),
                        brier=np.mean((v-y)**2),correct=hits,accuracy=hits/len(a),
                        acc_lo=wilson(hits,len(a))[0],acc_hi=wilson(hits,len(a))[1],
                        observed=y.mean(),mean_probability=v.mean(),class3_ok=n3,
                        class3_accuracy=n3/len(a),macro_recall=st.mean(
                            [sum(h==g and t==g for h,t in zip(pred3,target))/target.count(g)
                             for g in sorted(set(target))]),
                        top1=alt["top1"],top3=alt["top3"]))
    contrasts=[]
    for m,b in [("norm","field"),("raw","field"),("norm","raw"),("raw","old_raw"),
                ("norm","old_norm"),("learned","field"),("learned","norm"),("score","base")]:
        d=rs@(ll[m]-ll[b])/len(a)
        l,u=ci(d[1:])
        contrasts.append(dict(sample=tag,model=m,reference=b,n=len(a),delta_logloss=d[0],lo=l,hi=u))
    return out,contrasts


def ranked_hits(a,arm):
    hits=top3=combined=known=0
    for r in a:
        p=r["probs"][arm]
        specific=rank({j:p[j] for j in JOURNALS})
        j=r["journal"]
        hits+=int(j==specific[0])
        top3+=int(j in specific)
        combined+=int(j==rank(p,1)[0])
        known+=int(j!="OTHER")
    n=len(a)
    return dict(n=n,in_catalog=known,top1=hits,top1_rate=hits/n,
                top1_lo=wilson(hits,n)[0],top1_hi=wilson(hits,n)[1],
                top3=top3,top3_rate=top3/n,top3_lo=wilson(top3,n)[0],
                top3_hi=wilson(top3,n)[1],including_other_bucket=combined)


def pairs(test):
    result=[]
    for a,b in PAIRS:
        k=a+"/"+b
        chosen=[r for r in test if k in r["pairs"] and r["journal"] in (a,b)]
        if not chosen or len({r["journal"] for r in chosen})<2:
            continue
        y=np.array([r["journal"]==a for r in chosen])
        v=np.array([r["pairs"][k][a] for r in chosen])
        correct=((v>=.5)==y)
        strong=(v>=.8)|(v<=.2)
        n=len(v)
        h=int(correct.sum())
        ns,hs=int(strong.sum()),int(correct[strong].sum())
        z=np.array([r["norm"] for r in chosen])
        result.append(dict(pair=k,n=n,first_n=int(y.sum()),second_n=n-int(y.sum()),
                           correct=h,accuracy=h/n,lo=wilson(h,n)[0],hi=wilson(h,n)[1],
                           balanced_accuracy=(correct[y].mean()+correct[~y].mean())/2,
                           majority=max(y.mean(),1-y.mean()),auc_score=auc_one(y,z),
                           auc_prob=auc_one(y,v),brier=np.mean((v-y)**2),
                           strong_n=ns,strong_ok=hs,strong_coverage=ns/n,
                           strong_lo=wilson(hs,ns)[0],strong_hi=wilson(hs,ns)[1]))
    return result


def describe(a):
    if not a:
        return dict(n=0,q25=None,median=None,q75=None,mean=None,sd=None,adjusted_median=None)
    x=[r["q2"] for r in a]
    q1,q2,q3=np.quantile(x,[.25,.5,.75])
    return dict(n=len(a),q25=q1,median=q2,q75=q3,mean=st.mean(x),
                sd=st.stdev(x) if len(a)>1 else None,adjusted_median=st.median(r["norm"] for r in a))


def distributions(all_rows):
    groups=[]
    counts=[]
    for sample,full in grouped(all_rows,lambda r:r["split"]).items():
        for key in ("class","journal","field","category","task","journal_field"):
            strata=grouped(full,lambda r:r[key] if key!="journal_field" else r["journal"]+"/"+r["field"])
            for g,members in strata.items():
                a=[r for r in members if r["S"]]
                base=dict(sample=sample,by=key,group=g,drawn=len(members))
                stats=describe(a)
                if sample!="train" and a:
                    hh=ranked_hits(a,"norm")
                    stats.update(top1=hh["top1"],top3=hh["top3"])
                    inner=[r for r in a if r["class"]!="OTHER"]
                    stats["tier_ok"]=sum((class_prob(r["probs"]["norm"])["C"]<=.5)==(r["class"]!="C") for r in inner)
                    stats["tier_n"]=len(inner)
                    stats["score_auc"]=auc_one([r["class"]!="C" for r in inner],[r["q2"] for r in inner])
                groups.append(dict(base,**stats))
                if key in ("class","journal"):
                    for lo,hi in BINS:
                        k=sum(lo<=r["q2"]<hi for r in a)
                        counts.append(dict(base,n=len(a),lo=lo,hi_exclusive=hi,count=k,
                                           fraction=k/len(a) if a else None))
    for r in groups:
        for k in ("top1","top3","tier_ok","tier_n","score_auc"):
            r.setdefault(k,None)
    write(RESULTS/"distributions.csv",groups)
    write(RESULTS/"score_bins.csv",counts)


def calibration(a,tag):
    out=[]
    for axis,bins in (("p",[(i/5,(i+1)/5) for i in range(5)]), ("q",BINS)):
        for l,h in bins:
            sub=[]
            for r in a:
                p=1-class_prob(r["probs"]["norm"])["C"]
                if l<=(p if axis=="p" else r["q2"])<h:
                    sub.append((p,r["class"]))
            n=len(sub)
            pos=sum(k!="C" for _,k in sub)
            out.append(dict(sample=tag,axis=axis,lo=l,hi=h,n=n,positive=pos,
                            mean_probability=st.mean(v for v,_ in sub) if n else None,
                            rate=pos/n if n else None,ci_lo=wilson(pos,n)[0],ci_hi=wilson(pos,n)[1]))
    return out


def gaps(test):
    rng=np.random.default_rng(SEED+1)
    output=[]
    for domains,anchors in BLOCKS:
        js=anchors+(("PRL",) if "Astro" in domains else ())
        parts=[]
        for j in js:
            a=[r for r in test if r["journal"]==j]
            groups=[[r for r in a if r["field"]==g] for g in domains]
            if any(len(g)==0 for g in groups):
                continue
            table=[]
            for g in groups:
                vals=np.array([[r["q2"],r["norm"]] for r in g])
                ix=rng.integers(len(g),size=(B,len(g)))
                ix=np.vstack([np.arange(len(g)),ix])
                table.append(np.median(vals[ix],axis=1))
            table=np.stack(table)
            parts.append(np.abs(table-table.mean(axis=0)).mean(axis=0))
            d=table[0]-table[-1]
            output.append(gap_row(domains[0]+"-"+domains[-1],j,d))
        if parts:
            output.append(gap_row("MAD:"+"+".join(domains),"all",np.mean(parts,axis=0)))
    return output


def gap_row(metric,j,d):
    change=d[:,1]-d[:,0]
    return dict(contrast=metric,journal=j,raw=d[0,0],lo_raw=ci(d[1:,0])[0],hi_raw=ci(d[1:,0])[1],
                adj=d[0,1],lo_adj=ci(d[1:,1])[0],hi_adj=ci(d[1:,1])[1],
                delta=change[0],lo=ci(change[1:])[0],hi=ci(change[1:])[1])


def errors(test):
    out=[]
    for r in test:
        p=r["probs"]["norm"]
        pc=class_prob(p)
        j=rank({k:p[k] for k in JOURNALS})[0]
        true=r["class"]
        out.append(dict(blind=r["blind"],split=r["split"],id=r["id"],doi=r["doi"],
                        journal=r["journal"],position=true,first=j,first_prob=p[j],exact=int(j==r["journal"]),
                        p_ab=1-pc["C"],tier_ok=None if true=="OTHER" else int((pc["C"]<=.5)==(true!="C")),
                        q=r.get("q2"),q_adj=r.get("norm"),category=r["category"],field=r["field"],
                        task=r["task"],pages=r["pages"],evidence=r["evidence"],flag=r["flag"]))
    return sorted(out,key=lambda r:(-r["first_prob"],r["blind"]))


def sensitivity(test):
    out=[]
    for label,drop in [("primary",set()),("narrow",{"ApJL","PRXQuantum","NatCommun","SciAdv"})]:
        y=[r["class"]!="C" and r["journal"] not in drop for r in test]
        for k in ("q1","q2","old_norm","norm"):
            x=[r[k] for r in test]
            d=auc_series(y,x,resample(test))
            lo,hi=ci(d[1:])
            out.append(dict(definition=label,variable=k,n=len(y),positive=sum(y),auc=d[0],lo=lo,hi=hi))
    return out


def historical():
    records=list(rows(DATA/"frame_counts.csv"))
    out=[]
    for scope in ("all","catalog"):
        t=[r for r in records if scope=="all" or r["journal"]!="OTHER"]
        model=priors(t,population=True)
        for yr in (2023,2024):
            for mode in ("base","field"):
                n=k=s3=others=comb=0
                for r in t:
                    if int(r["year"])!=yr:
                        continue
                    p=model["base"] if mode=="base" else model["by_category"].get(
                        r["category"],model["by_field"].get(r["field"],model["base"]))
                    ranks=rank({j:p[j] for j in JOURNALS})
                    i=int(r["n"])
                    n+=i
                    k+=i*(r["journal"]==ranks[0])
                    s3+=i*(r["journal"] in ranks)
                    others+=i*(r["journal"]=="OTHER")
                    comb+=i*(r["journal"]==rank(p,1)[0])
                out.append(dict(scope=scope,year=yr,prior=mode,n=n,other=others,top1=k,
                                top1_rate=k/n,top3=s3,top3_rate=s3/n,combined=comb))
    return out

def cite_order(a,tag):
    out=[]
    for restrict in ("year_journal","year_journal_field","year_journal_task"):
        scope=lambda r:(r["year"],r["journal"],r["field"] if restrict.endswith("_field")
                        else r["task"] if restrict.endswith("_task") else "*")
        v=[r for r in a if r.get("cited_by","")!="" and r.get("crossref_type")=="journal-article"
           and r["journal"]!="OTHER"]
        good=bad=ties=0
        sizes=[]
        for key,group in grouped(v,scope).items():
            if len(group)<2:
                continue
            g=b=0
            for n, x in enumerate(group):
                for y in group[n+1:]:
                    diff=(x["q2"]-y["q2"])*(int(x["cited_by"])-int(y["cited_by"]))
                    if diff>0: g+=1
                    elif diff<0: b+=1
                    else: ties+=1
            good+=g
            bad+=b
            if g+b:
                sizes.append(g/(g+b))
        out.append(dict(sample=tag,match=restrict,n=len(v),groups=len(sizes),same=good,
                        opposite=bad,ties=ties,pair_rate=good/(good+bad) if good+bad else None,
                        group_rate=st.mean(sizes) if sizes else None))
    return out


def summarize():
    lock(True)
    all_rows=collect()
    test=[r for r in all_rows if r["split"]=="test" and r["S"]]
    free=[r for r in all_rows if r["split"]=="open" and r["S"]]
    within=[r for r in free if r["journal"]!="OTHER"]
    subset={"test":test,"open_in":within}
    if (DATA/"crossref.csv").exists():
        clean=lambda r:(r["v1_earlier"]=="yes" and r["page1_marker"]=="no" and not r["flag"]
                        and r["crossref_type"]=="journal-article" and r["online"] and r["online"]>r["v1_submitted"])
        subset.update(test_clean=[r for r in test if clean(r)],open_clean=[r for r in within if clean(r)])
        write(RESULTS/"citation_order.csv",cite_order(test,"test")+cite_order(
            [r for r in all_rows if r["split"]!="open" and r["S"]],"panel"))
    metrics,contrasts,cal=[],[],[]
    exact=[]
    for tag,s in subset.items():
        if len(s)<2 or len({r["class"]!="C" for r in s})<2:
            continue
        m,c=prob_metrics(s,tag)
        metrics+=m
        contrasts+=c
        cal+=calibration(s,tag)
    for tag,s in dict(**subset,open=free,
                      all_test=[r for r in all_rows if r["split"]=="test"],
                      all_open=[r for r in all_rows if r["split"]=="open"]).items():
        if not s:
            continue
        for arm in ARMS:
            exact.append(dict(sample=tag,model=arm,**ranked_hits(s,arm)))
    write(RESULTS/"metrics.csv",metrics)
    write(RESULTS/"contrasts.csv",contrasts)
    write(RESULTS/"calibration.csv",cal)
    write(RESULTS/"venue_hits.csv",exact)
    write(RESULTS/"pairs.csv",pairs(test))
    write(RESULTS/"normalization.csv",gaps(test))
    write(RESULTS/"sensitivity.csv",sensitivity(test))
    write(RESULTS/"frame_baseline.csv",historical())
    write(RESULTS/"cases.csv",errors([r for r in all_rows if r["split"]!="train"]))
    distributions(all_rows)
    print("Total, scored test, scored open, open inside:",len(all_rows),len(test),len(free),len(within))
    print(contrasts[0])


if __name__=="__main__":
    summarize()

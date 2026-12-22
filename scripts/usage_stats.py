"""Exploratory within-corpus comparison of concrete citation roles against earlier grades."""
from collections import Counter, defaultdict
from datetime import date
import numpy as np

from paper_eval.catalog import DATA, RESULTS, rows, write, h, file_hash
from scripts.evaluate import auc_series, ci, resample
from scripts.usage_grade import PAIR_HASH
from scripts.validate import verify

LABEL_HASH="b35b58fe55dc2294a22d49391e099d40237958e1a29111faabbb7061a976799f"


def merge():
    assert file_hash(DATA/"usage_pairs.csv")==PAIR_HASH
    assert file_hash(DATA/"usage_labels.csv")==LABEL_HASH
    pairs=list(rows(DATA/"usage_pairs.csv"))
    labels=list(rows(DATA/"usage_labels.csv"))
    paper={r["id"]:r for r in rows(RESULTS/"all_papers.csv")}
    result=[]
    grouped=defaultdict(list)
    for i,(r,s) in enumerate(zip(pairs,labels,strict=True),1):
        k=r["earlier"]
        j=r["later"]
        a,b=paper[k],paper[j]
        assert r["pair"]==s["pair"]==h("use-eval-v1",k+"/"+j)[:12]
        assert r["primary"]==str(int(k not in grouped))
        assert (date.fromisoformat(b["v1_date"])-date.fromisoformat(a["v1_date"])).days==int(r["days"])>=90
        assert a["kind"]==b["kind"]=="journal-article" and a["S"] and b["S"]
        obj=dict(index=i,**r,code=s["code"],body_pages=s["pages"],reason=s["reason"],
                 V=int(a["V"]),q=float(a["q"]),I3=int(a["I3"]),journal=a["journal"],position=a["position"],
                 field=a["field"],task=a["task"],flag=a["flag"],later_flag=b["flag"],
                 earlier_url=a["arxiv_url"],
                 later_url=f'https://arxiv.org/pdf/{j}v1#page={s["pages"].split(",")[0] or r["ref_page"]}',
                 reference_url=f'https://arxiv.org/pdf/{j}v1#page={r["ref_page"]}')
        grouped[k].append(obj)
        result.append(obj)
    assert len({r["pair"] for r in pairs})==len(pairs)
    assert [r["pair"] for r in pairs]==sorted(r["pair"] for r in pairs)
    return result,grouped


def samples(grouped):
    main=[a[0] for a in grouped.values() if a[0]["code"] in ("U","T","B")]
    first=[]
    for block in grouped.values():
        # Keep each earlier work once, selecting the strongest observed role.
        for code in ("U","T","B"):
            match=next((r for r in block if r["code"]==code),None)
            if match:
                first.append(match)
                break
    return {
        "primary":main,
        "only_U":main,
        "no_author_match":[r for r in main if r["author_match"]=="none"],
        "no_flags":[r for r in main if not r["flag"] and not r["later_flag"]],
        "catalog":[r for r in main if r["position"]!="OTHER"],
        "any_observed":first,
    }


def metrics(part,tag):
    weights=resample([dict(stratum="all") for r in part])
    y=np.array([r["code"]=="U" or (r["code"]=="T" and tag!="only_U") for r in part])
    if len(set(y))<2:
        return []
    series={k:[r[k] for r in part] for k in ("V","q","I3")}
    if all(r["position"]!="OTHER" for r in part):
        series["AB"]=[int(r["position"]!="C") for r in part]
    scores={k:auc_series(y,v,weights) for k,v in series.items()}
    output=[]
    for k,z in scores.items():
        lo,hi=ci(z[1:])
        diff=scores["V"]-z
        d,e=ci(diff[1:])
        x=np.array(series[k])
        output.append(dict(sample=tag,predictor=k,n=len(y),used=int(sum(y)),references=len({r["later"] for r in part}),
                           auc=z[0],lo=lo,hi=hi,median_positive=np.median(x[y]),median_background=np.median(x[~y]),
                           V_minus=diff[0],d_lo=d,d_hi=e))
    return output


def main():
    verify()
    records,groups=merge()
    write(RESULTS/"usage.csv",records)
    stats=[]
    print("Links",Counter(r["code"] for r in records))
    for name,part in samples(groups).items():
        print(name,len(part),Counter(r["code"] for r in part))
        stats+=metrics(part,name)
    write(RESULTS/"usage_metrics.csv",stats)
    print("Primary fields",Counter(part[0]["field"] for part in groups.values()))


if __name__=="__main__":
    main()

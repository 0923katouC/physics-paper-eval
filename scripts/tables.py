"""Public, one-row-per-PDF crosswalk across three disjoint retrospective tests."""
from collections import Counter
from math import fsum
from statistics import mean,median
from paper_eval.catalog import DATA,RESULTS,CLASS,rows,write
from paper_eval.model import rank,add_scores
from paper_eval.score import LEAVES
from scripts.corrected import adjudicate
from scripts.matched_stats import merge as matched
from scripts.validation_stats import merge as validation
from scripts.evaluate import grouped
from scripts.validate import verify


def consolidated():
    a,_=adjudicate()
    b=matched()
    c=validation()
    repairs={r["id"]:r for path in (DATA/"doi_repairs.csv",DATA/"matched/doi_repairs.csv") for r in rows(path)}
    out=[]
    for name,batch in [("first",a),("matched",b),("validation",c)]:
        for r in batch:
            n=r["id"]
            ok=bool(r["S"])
            lab=r["journal"]
            split=r.get("split",name)
            if name=="first":
                g=r["crossref_type"]
                p=r["probs"]["norm"] if split!="train" else {}
                p={j:t for j,t in p.items() if j!="OTHER"}
                qa=r.get("norm")
                model="norm" if p else ""
            else:
                g=r["kind"] if n not in repairs else "journal-article"
                model="joint" if name=="matched" else "calibrated"
                p=r["p"][model]
                qa=r["adjusted"]
            top=rank(p,3) if p and ok else []
            score=add_scores(r) if ok else {}
            item={k:r[k] for k in ["blind","id","category","field","task","flag","pages","evidence",*LEAVES]}
            info=repairs.get(n,{})
            doi=info.get("verified_doi",r["doi"])
            x=fsum(p.values()) if top else 0
            cond={k:fsum(a for j,a in p.items() if CLASS[j]==k)/x for k in "ABC"} if top else {}
            abstained=not bool(r["S"])
            out.append(dict(cohort=split,year="20"+n[:2],**item,weight_coverage=90 if ok else "",
                           q=score.get("q2"),q_adj=qa,q_old_weights=score.get("q1"),journal=lab,
                           position=CLASS[lab],kind=g,container=info.get("container",r["container"]),
                           v1_date=r.get("v1_submitted",r.get("v1")),online=info.get("online",r["online"]),
                           page1=r.get("page1_marker",r.get("page1")),doi_repaired=int(n in repairs),
                           model=model if not abstained else "",first=top[0] if top else "",
                           second=top[1] if top else "",third=top[2] if top else "",
                           first_probability=p[top[0]] if top else "",
                           p_other=r["probs"]["norm"].get("OTHER",0) if top and name=="first" else "",
                           p_A=cond.get("A"),p_B=cond.get("B"),p_C=cond.get("C"),
                           binary_hit=int((cond["A"]+cond["B"]>=0.5)==(CLASS[lab]!="C")) if top and lab!="OTHER" else "",
                           first_hit=int(top[0]==lab) if top else "",top3_hit=int(lab in top) if top else "",
                           arxiv_url=f'https://arxiv.org/pdf/{n}v1'+(f'#page={r["pages"].split(",")[0]}' if ok else ""),
                           doi=doi,doi_url="https://doi.org/"+doi,pdf_sha256=r["pdf_sha256"]))
    assert len({r["id"] for r in out})==len({r["doi"] for r in out})==1289
    assert sum(bool(r["S"]) for r in out)==1284
    assert all(r["container"] and r["v1_date"] for r in out)
    assert sum(r["doi_repaired"] for r in out)==3
    assert sum(r["binary_hit"] for r in out if r["cohort"]=="test")==261
    for key,n in [("test",87),("open",22),("matched",109),("validation",82)]:
        assert sum(r["first_hit"] for r in out if r["cohort"]==key and r["first_hit"]!="")==n
    return out


def main():
    verify()
    a=consolidated()
    write(RESULTS/"all_papers.csv",a)
    stats=[]
    for split,batch in grouped(a,lambda r:r["cohort"]).items():
        for column in ("field","category","task","journal","position"):
            for g,part in grouped(batch,lambda r:r[column]).items():
                s=[r for r in part if r["S"]]
                if not s:
                    continue
                stats.append(dict(cohort=split,by=column,group=g,n=len(s),median=median(r["q"] for r in s),
                                  adjusted_median=median(r["q_adj"] for r in s),mean=mean(r["q"] for r in s),
                                  **{k:mean(int(r[k]) for r in s) for k in LEAVES}))
    write(RESULTS/"item_means.csv",stats)
    print("Scored",Counter(r["cohort"] for r in a if r["S"]))
    print("Types",Counter(r["kind"] for r in a))
    print("Tasks",Counter(r["task"] for r in a))


if __name__=="__main__":
    main()

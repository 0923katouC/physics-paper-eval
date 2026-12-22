"""Secondary checks added during masked reading. Run only after revealing outcomes."""
from paper_eval.catalog import DATA, RESULTS, rows, write
from paper_eval.model import adjusted, fit, predict, ARMS, class_prob
from scripts.evaluate import collect, prob_metrics, grouped, wilson
from scripts.lock import lock

HISTORY = set("1403.3985 1502.00612 1602.03837 1606.04855 1109.4897 1203.3433 2103.11769 "
              "2212.09153 2307.12008 2308.04353 2308.06256".split())


def eligible(r):
    return r["S"] and not r["flag"] and r["id"] not in HISTORY


def revised(r,model):
    result=dict(r)
    result["norm"]=adjusted(r["q2"],r["field"],model["ll"]["norm"]["offsets"])
    result["probs"]={a:predict(model,r["category"],r["q1"] if a.startswith("old") else r["q2"],
                               population=r["split"]=="open",arm=a,items=r) for a in ARMS}
    return result


def main():
    lock(True)
    all_rows=collect()
    train=[r for r in all_rows if r["split"]=="train" and eligible(r)]
    model=fit(train,rows(DATA/"prior.csv"))
    stats=[]
    for split in ["test","open"]:
        a=[r for r in all_rows if r["split"]==split and eligible(r) and r["class"]!="OTHER"]
        for name,sample in [("unchanged",a),("refit",[revised(r,model) for r in a])]:
            metrics,contrasts=prob_metrics(sample,split)
            for row in metrics:
                if row["model"] in ("norm","field"):
                    c=contrasts[0]
                    stats.append(dict(fit=name,**row,delta=c["delta_logloss"],lo=c["lo"],hi=c["hi"]))
    write(RESULTS/"recognition.csv",stats)
    counts=[]
    for split,a in grouped(all_rows,lambda r:r["split"]).items():
        counts.append(dict(split=split,drawn=len(a),scored=sum(bool(r["S"]) for r in a),
                           L=sum(r["flag"]=="L" for r in a),R=sum(r["flag"]=="R" for r in a),
                           history=sum(r["id"] in HISTORY for r in a),unflagged_scored=sum(bool(eligible(r)) for r in a),
                           no_pdf=sum(not r["pdf_sha256"] for r in a),
                           registered=sum(bool(r.get("crossref_type")) for r in a),
                           article=sum(r.get("crossref_type")=="journal-article" for r in a),
                           v1_before_pub=sum(r.get("v1_earlier")=="yes" for r in a),
                           v1_not_before=sum(r.get("v1_earlier")=="no" for r in a),
                           marker=sum(r.get("page1_marker")=="yes" for r in a)))
    write(RESULTS/"audit_counts.csv",counts)
    detailed=[]
    for r in all_rows:
        d={k:v for k,v in r.items() if k not in ("probs","pairs")}
        detailed.append(d)
    columns=list(dict.fromkeys(k for r in detailed for k in r))
    write(RESULTS/"paper_scores.csv",sorted(detailed,key=lambda r:r["blind"]),columns)
    table=[]
    for split in ("test","open"):
        a=[r for r in all_rows if r["split"]==split and r["S"] and r["class"]!="OTHER"]
        for arm in ("norm","field","learned"):
            for side in (0,1):
                u=[r for r in a if (class_prob(r["probs"][arm])["C"]<=.5)==bool(side)]
                strong=[r for r in u if max(1-class_prob(r["probs"][arm])["C"],
                                            class_prob(r["probs"][arm])["C"])>=.80]
                for kind,t in (("all",u),("strong",strong)):
                    n=len(t)
                    count=sum((r["class"]!="C")==bool(side) for r in t)
                    table.append(dict(split=split,arm=arm,side="AB" if side else "C",cut=kind,
                                      total=len(a),n=n,correct=count,lo=wilson(count,n)[0],hi=wilson(count,n)[1]))
    write(RESULTS/"thresholds.csv",table)
    if any(r.get("container") for r in all_rows):
        by=grouped(all_rows,lambda r:(r["journal"],r["container"],r["crossref_type"],r["issn"]))
        write(RESULTS/"registration.csv",(dict(journal=j,container=name,kind=k,issn=issn,n=len(a))
                                          for (j,name,k,issn),a in by.items()))


if __name__=="__main__":
    main()

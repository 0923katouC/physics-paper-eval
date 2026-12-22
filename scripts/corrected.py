"""Audit the published container without changing the locked DOI-rule target."""
from html import unescape
from math import fsum
from paper_eval.catalog import DATA,RESULTS,CLASS,rows,write
from paper_eval.registration import registered
from paper_eval.model import ARMS,rank
from scripts.evaluate import collect,ranked_hits,prob_metrics,errors,calibration
from scripts.lock import lock


def adjudicate():
    repairs={r["id"]:r for r in rows(DATA/"doi_repairs.csv")}
    a=collect()
    events=[]
    for r in a:
        original=r["journal"]
        initial=r["doi"]
        if r["id"] in repairs:
            info=repairs[r["id"]]
            assert info["snapshot_doi"]==initial and not r["crossref_type"]
            r.update(doi=info["verified_doi"],issn=info["issn"],online=info["online"],
                     container=info["container"],crossref_type="journal-article")
        if not r["crossref_type"]:
            raise ValueError(f"unresolved registration {r['id']}")
        r["container"]=unescape(r["container"])
        journal=registered(r["issn"])
        r.update(journal=journal,**{"class":CLASS[journal]})
        if original!=journal or initial!=r["doi"] or r["crossref_type"]!="journal-article":
            events.append(dict(blind=r["blind"],id=r["id"],split=r["split"],original=original,
                               verified=journal,original_doi=initial,doi=r["doi"],
                               container=r["container"],record_type=r["crossref_type"]))
    return a,events


def main():
    lock(check=True)
    sample,events=adjudicate()
    write(RESULTS/"registration_changes.csv",events)
    detail=errors([r for r in sample if r["split"]!="train"])
    original={r["blind"]:r for r in rows(RESULTS/"cases.csv")}
    info={r["blind"]:r for r in sample}
    for r in detail:
        k=r["blind"]
        r.update(snapshot_journal=original[k]["journal"],snapshot_doi=original[k]["doi"],
                 registered_container=info[k]["container"],kind=info[k]["crossref_type"])
    write(RESULTS/"cases_verified.csv",detail)
    open_all=[r for r in sample if r["split"]=="open"]
    open_j=[r for r in open_all if r["crossref_type"]=="journal-article"]
    all_test=[r for r in sample if r["split"]=="test"]
    assert all(r["crossref_type"]=="journal-article" for r in all_test)
    subsets=dict(test=all_test,draw=open_all,articles=open_j,
                 articles_scored=[r for r in open_j if r["S"]],
                 inside=[r for r in open_j if r["journal"]!="OTHER" and r["S"]])
    hit=[]
    for name,s in subsets.items():
        for arm in ARMS:
            hit.append(dict(sample=name,model=arm,**ranked_hits(s,arm)))
    write(RESULTS/"verified_venue.csv",hit)
    cls=[]
    differences=[]
    for g in ["test","inside"]:
        a=subsets[g]
        strict=[r for r in a if r["online"] and r["online"]>r["v1_submitted"]
                and r["page1_marker"]=="no" and not r["flag"] and
                (not r["published"] or r["published"]>r["v1_submitted"])]
        for name,items in [(g,a),(g+"_early",strict)]:
            m,d=prob_metrics(items,name)
            cls.extend(m)
            differences.extend(d)
    write(RESULTS/"verified_class.csv",cls)
    write(RESULTS/"verified_contrasts.csv",differences)
    write(RESULTS/"verified_bins.csv",calibration(subsets["test"],"test")+calibration(subsets["inside"],"inside"))
    print("Amendments",len(events),"sample sizes",{k:len(v) for k,v in subsets.items()})


if __name__=="__main__":
    main()

"""Independent integrity and metric checks, no source PDFs or credentials needed."""
from collections import Counter
import json
import unittest
import numpy as np
from sklearn.metrics import accuracy_score, brier_score_loss, log_loss, roc_auc_score

from paper_eval.catalog import CLASS,DATA,JOURNALS,RESULTS,rows
from paper_eval.matched import OUT,PATH
from paper_eval.tempering import REPORT,VALID,learn
from paper_eval.registration import registered
from scripts.corrected import adjudicate
from scripts.validation_stats import merge as latest
from scripts.matched_stats import merge as second
from scripts.validate import verify


class Release(unittest.TestCase):
    def test_original_group_metrics(self):
        a,_=adjudicate()
        for name,s in [("test",[r for r in a if r["split"]=="test"]),
                       ("inside",[r for r in a if r["split"]=="open" and r["class"]!="OTHER" and r["S"]])]:
            y=np.array([int(r["class"]!="C") for r in s])
            for row in rows(RESULTS/"verified_class.csv"):
                if row["sample"]!=name:
                    continue
                p=[r["probs"][row["model"]] for r in s]
                v=np.array([sum(t[j] for j in JOURNALS if CLASS[j]!="C")/(1-t.get("OTHER",0)) for t in p])
                for k,val in [("auc",roc_auc_score(y,v)),("logloss",log_loss(y,v)),
                              ("brier",brier_score_loss(y,v)),("accuracy",accuracy_score(y,v>=.5))]:
                    self.assertAlmostEqual(float(row[k]),val,places=10)

    def test_dates_and_duplicates(self):
        d,_=adjudicate()
        t=second()
        u=latest()
        for r in t:
            if r["id"]=="2511.17738":
                fix=next(rows(PATH/"doi_repairs.csv"))
                self.assertEqual(r["doi"],fix["snapshot_doi"])
                self.assertEqual(r["journal"],registered(fix["issn"]))
            else:
                self.assertEqual(r["journal"],r["registered"])
        self.assertTrue(all(r["journal"]==r["registered"] for r in u))
        all_rows=d+t+u
        self.assertEqual(len(all_rows),1289)
        self.assertEqual(len([r for r in all_rows if r["S"]]),1284)
        for k in ("blind","id","doi","pdf_sha256"):
            self.assertEqual(len({r[k] for r in all_rows}),1289)
        self.assertTrue(all(len(r["pdf_sha256"])==64 for r in all_rows))
        self.assertEqual(sum(1 for r in d if r["crossref_type"]=="proceedings-article"),3)
        self.assertEqual(set(r["journal"] for r in d if r["split"]=="test"),set(JOURNALS))

    def test_forecast_metrics(self):
        for a,out in ((second(),OUT),(latest(),REPORT)):
            b=[r for r in a if r["S"]]
            for row in rows(out/"metrics.csv"):
                if row["sample"]!="all":
                    continue
                prob=[r["p"][row["arm"]] for r in b]
                idx=np.array([sorted(p).index(r["journal"]) for p,r in zip(prob,b)])
                x=np.array([[p[j] for j in sorted(p)] for p in prob])
                np.testing.assert_allclose(x.sum(1),1,atol=1e-12)
                self.assertAlmostEqual(log_loss(idx,x,labels=[0,1,2,3]),float(row["logloss"]),places=10)
                self.assertEqual(int((np.argmax(x,axis=1)==idx).sum()),int(row["correct"]))
                self.assertAlmostEqual(np.mean(np.sum((x-np.eye(4)[idx])**2,axis=1)),float(row["brier"]),places=10)

    def test_frozen_strengths(self):
        verify()
        learned=learn()
        saved=json.loads((REPORT/"strengths.json").read_text())
        for group,values in learned.items():
            np.testing.assert_allclose(values,saved[group],atol=1e-5)

    def test_early_and_unflagged(self):
        for a in (second(),latest()):
            for r in a:
                if r["early"]:
                    self.assertTrue(r["online"]>r["v1"])
                    self.assertFalse(r["flag"])
                    self.assertEqual(r["page1"],"no")

    def test_calculator(self):
        html=(DATA.parent/"calculator.html").read_text()
        head='<script id="dataset" type="application/json">'
        data=json.loads(html.split(head)[1].split("</script>")[0])
        self.assertEqual(len(data["records"]),951)
        self.assertEqual(Counter(r["split"] for r in data["records"]),
                         dict(test=323,open=120,matched=304,validation=204))
        self.assertEqual(data["strengths"],json.loads((REPORT/"strengths.json").read_text()))


if __name__=="__main__":
    unittest.main()

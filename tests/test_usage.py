"""Check selection, nesting of reference roles and AUC independently of the report code."""
from collections import Counter
import unittest
from sklearn.metrics import roc_auc_score

from paper_eval.catalog import DATA, RESULTS, rows, h
from scripts.usage_stats import merge, samples
from scripts.usage_pairs import author_keys
from scripts.usage_context import CITE, contains


class Use(unittest.TestCase):
    def test_primary_is_fixed(self):
        pairs, groups=merge()
        self.assertEqual(len(pairs),158)
        self.assertEqual(len(groups),89)
        self.assertEqual(len(set(r["later"] for r in pairs)),117)
        for earlier,pool in groups.items():
            first=min(pool,key=lambda r:h("use-eval-v1",earlier+"/"+r["later"]))
            self.assertEqual([r["pair"] for r in pool if r["primary"]=="1"],[first["pair"]])
            self.assertTrue(all(r["earlier"]!=r["later"] and int(r["days"])>=90 for r in pool))
        self.assertEqual(Counter(r["code"] for r in pairs),dict(U=44,T=11,B=103))
        self.assertEqual(Counter(r[0]["code"] for r in groups.values()),dict(U=22,T=7,B=60))

    def test_recompute_auc(self):
        _,groups=merge()
        studies=samples(groups)
        self.assertEqual(sum(any(r["code"] in ("U","T") for r in block) for block in groups.values()),37)
        for m in rows(RESULTS/"usage_metrics.csv"):
            s=studies[m["sample"]]
            y=[r["code"]=="U" or (r["code"]=="T" and m["sample"]!="only_U") for r in s]
            x=[int(r["position"] in ("A","B")) if m["predictor"]=="AB" else r[m["predictor"]] for r in s]
            self.assertEqual(sum(y),int(m["used"]))
            self.assertAlmostEqual(float(m["auc"]),roc_auc_score(y,x),places=11)
            self.assertLessEqual(float(m["lo"]),float(m["hi"]))

    def test_assembled_table(self):
        a=list(rows(RESULTS/"all_papers.csv"))
        self.assertEqual(len(a),1289)
        self.assertEqual(sum(r["first"]!="" for r in a),949)
        self.assertEqual(sum(int(r["doi_repaired"]) for r in a),3)
        self.assertEqual(sum(r["cohort"]=="test" and r["binary_hit"]=="1" for r in a),261)
        self.assertEqual(sum(r["cohort"]=="open" and r["kind"]=="journal-article" for r in a),117)
        for r in a:
            if r["first"]:
                self.assertAlmostEqual(sum(float(r[k]) for k in ("p_A","p_B","p_C")),1)
                self.assertEqual(r["first_hit"]=="1",r["first"]==r["journal"])
                self.assertEqual(r["top3_hit"]=="1", r["journal"] in [r[k] for k in ("first","second","third")])

    def test_author_and_range(self):
        self.assertEqual(author_keys([["García","Luis",""]]),({("garcia","l")},False))
        self.assertTrue(author_keys([["A collaboration","",""]])[1])
        for text,n in (("[see e.g., 10–131]",60),("[1, 3-5, 9]",4),("[e.g. 28]",28)):
            self.assertIsNotNone(CITE.fullmatch(text))
            self.assertTrue(contains(text,n))
        self.assertFalse(contains("[1, 3-5, 9]",8))


if __name__=="__main__":
    unittest.main()

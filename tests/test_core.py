import math
from pathlib import Path
import unittest

from paper_eval.catalog import CLASS, JOURNALS, field, identify, quota
from paper_eval.model import (ARMS, add_scores, class_prob, fit, pair_predict, predict,
                              shifts, adjusted)
from paper_eval.score import RULES, score, panel, LEAVES


class Arithmetic(unittest.TestCase):
    def test_weight_sums(self):
        for v in ("v1","v2","C"):
            w = RULES[v]
            self.assertEqual(sum(w.values()),100)
            self.assertEqual(score(dict.fromkeys(w,70),v)["score"],70)

    def test_missing_and_claim(self):
        x = dict.fromkeys(LEAVES,80)
        a = score(x,status="不通过")
        self.assertEqual((a["coverage"],a["innovation_coverage"],a["score"]),(90,80,80))
        self.assertEqual(a["bounds"],[72,82])
        self.assertEqual(a["claim_status"],"不通过")
        self.assertEqual(score(x,"v1")["coverage"],86.25)
        self.assertAlmostEqual(sum(a["contributions"].values()),80)
        for k in ("S","I3","V"):
            self.assertIsNone(score({**x,k:"材料不足"})["score"])
        self.assertIsNone(score(x,depth="abstract")["score"])
        self.assertIsNone(score(dict.fromkeys(RULES["C"],80),"C",blockers=["instrument"])["score"])

    def test_cutoffs(self):
        x = dict.fromkeys(LEAVES,75)
        self.assertEqual(score({**x,"I2":None})["innovation_coverage"],70)
        r = score({**x,"I2":None,"I4":None})
        self.assertEqual(r["coverage"],58)
        self.assertIsNone(r["score"])
        y = dict.fromkeys(RULES["v2"],60)
        y["P"] = 59
        self.assertTrue(score(y)["grade"].startswith("不及格"))
        self.assertEqual(score(dict.fromkeys(LEAVES,0))["score"],0)

    def test_bad_values(self):
        for value in (-1,101,float("inf"),float("nan"),"79",False):
            with self.assertRaises(ValueError):
                score({"S":value})
        with self.assertRaises(ValueError):
            panel({"S": 80})
        with self.assertRaises(ValueError):
            score({"journal":90})


class Predictions(unittest.TestCase):
    def test_matched_anchors(self):
        t = [dict(field=f,journal=j,q1=x,q2=x)
             for f,x in [("Astro",100),("GR",50),("HEP",60)]
             for j in ("PRD","JHEP","JCAP") for _ in range(4)]
        self.assertEqual(shifts(t)["Astro"]["offset"],2)
        self.assertEqual(shifts(t,True)["Astro"]["offset"],3)
        self.assertEqual(shifts(t[1:])["Astro"]["offset"],0)
        self.assertEqual(adjusted(0,"Astro",shifts(t)),0)
        self.assertEqual(adjusted(80,"Other",shifts(t)),80)

    def test_catalog(self):
        self.assertEqual(len(JOURNALS),34)
        self.assertEqual(sum(q for _,_,q in quota()),346)
        for doi,name in [("10.3847/2041-8213/a","ApJL"),("10.3847/1538-4357/a","ApJ"),
                         ("10.1103/PhysRevLett.6.4","PRL"),("10.1103/PhysRevD.4.3","PRD"),
                         ("10.1007/JHEP03(2021)004","JHEP"),("10.1088/1475-7516/2023/03/024","JCAP"),
                         ("10.1093/mnrasl/xx","OTHER"),("10.1103/aabb-ccdd","OTHER")]:
            self.assertEqual(identify(doi),name)
        self.assertEqual(field("physics.optics"),"Quantum")
        self.assertEqual(field("cond-mat.stat-mech"),"Dynamics")

    def test_separation(self):
        t=[dict(journal=j,field="HEP",category="hep-th",year="2021",split="train",
                **dict.fromkeys(LEAVES,70+(i*7+len(j))%23))
           for j in ("Nature","PRL","PRD","JHEP") for i in range(6)]
        m=fit(t,t)
        for a in ARMS:
            p=predict(m,"hep-th",80,arm=a,items=t[0])
            self.assertAlmostEqual(sum(p.values()),1)
            self.assertAlmostEqual(sum(class_prob(p).values()),1)
            self.assertTrue(all(0<=x<=1 for x in p.values()))
            if a not in ("base","score"):
                self.assertEqual(p["OTHER"],predict(m,"hep-th",arm="field")["OTHER"])
        self.assertAlmostEqual(sum(pair_predict(m,"PRL/PRD",80).values()),1)
        self.assertEqual(fit(t,t+[dict(t[0],year=2024,n=10**8)]),m)
        with self.assertRaises(ValueError):
            fit(t+[dict(t[0],split="test")],t)


if __name__ == "__main__":
    unittest.main()

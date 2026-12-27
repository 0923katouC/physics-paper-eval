"""Mechanical checks independent of the 2022 answers."""
from collections import defaultdict
import math
import unittest

from scipy.special import expit
from paired.draw import quota
from paper_eval.catalog import CLASS
from venue.evaluate import compare, fractions, descriptive
from venue.prompt import build, verify_compact
from venue import PROMPT
from venue.model import NAMES, fit, predict, raw, components, distribute
from venue.text import tokenize, POOL, DESIGN, side_logit


class ConditionalModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Artificial labels solely from published cell quotas. No archived outcomes.
        fixture=[]
        for part,field,c,j,n in quota("2020"):
            if part!="main":continue
            for _ in range(n):
                i=len(fixture)
                v=[60+(i*k+3)%25+int(CLASS[j]!="C")*2 for k in range(1,8)]
                t={u:(i%3-1)*.1*f for f,u in enumerate(POOL[c])}
                fixture.append(dict(year="2020",split="fit",blind=str(i),field=field,category=c,
                    position=CLASS[j],journal=j,items=v,other=dict(old=v[0],new=v[2],level=v[4]),
                    signals=dict(global_hits=42,local_hits=19,global_logit=(i%9-4)*.25,
                                 journal_logits=t)))
        cls.fixture=fixture
        cls.fitted=fit(fixture)
        cls.case={k:v for k,v in fixture[1].items() if k in ("category","field","items","other","signals")}

    def test_design(self):
        self.assertEqual(len(POOL),26)
        self.assertEqual(len(set(sum(POOL.values(),[]))),34)
        self.assertEqual(sum(DESIGN.values()),480)
        self.assertEqual(sum(1 for r in self.fixture if r["position"]=="C"),120)
        for c,share in self.fitted["shares"].items():
            self.assertAlmostEqual(sum(share.values()),2.)
            neutral={"journal_logits":dict.fromkeys(share,0.)}
            self.assertAlmostEqual(side_logit(neutral,share),0.)

    def test_denominators(self):
        out=predict(self.case,self.fitted)
        self.assertEqual(set(out["models"]),set(NAMES))
        for model in out["models"].values():
            self.assertAlmostEqual(sum(model["prob"].values()),1.)
            self.assertAlmostEqual(sum(p for j,p in model["prob"].items() if CLASS[j]!="C"),model["p"])
        self.assertAlmostEqual(expit(sum(components(self.case,self.fitted).values())),out["models"]["combined"]["p"])

    def test_score_is_separate(self):
        self.assertAlmostEqual(raw([80]*7)[0],80)
        for v in ([1]*6,[100]*6+[101], [False]*7,[math.nan]*7):
            with self.assertRaises(ValueError): raw(v)
        a=predict(self.case,self.fitted)
        b=predict(dict(self.case,signals=None),self.fitted)
        self.assertEqual(a["q"],b["q"])
        self.assertEqual(a["models"]["scope"]["p"],a["models"]["v22"]["p"])
        self.assertEqual(a["models"]["v22"],b["models"]["v22"])
        self.assertEqual(b["models"]["combined"],a["models"]["scores"])
        empty=predict(dict(self.case,items=None),self.fitted)
        self.assertIsNone(empty["q"])
        self.assertEqual(empty["models"]["combined"]["used"],"prior")

    def test_reject_leakage(self):
        with self.assertRaises(ValueError): predict(dict(self.case,doi="forbidden"),self.fitted)
        with self.assertRaises(ValueError): fit([dict(r,year="2022") for r in self.fixture])
        self.assertEqual(tokenize("JHEP PRL JCAP MNRAS Physical Review Letters Nature Astronomy \
               10.1103/physreva.example a@b.org arXiv:2201.00001 halo leptons"),["halo","leptons"])

    def test_constant_offset(self):
        j=self.fitted["shares"][self.case["category"]]
        x=self.case["signals"]
        y=dict(x,journal_logits={k:v+6 for k,v in x["journal_logits"].items()})
        self.assertAlmostEqual(side_logit(x,j),side_logit(y,j))
        for name,prob in distribute(.7,j,x,1.).items():
            self.assertAlmostEqual(prob,distribute(.7,j,y,1.)[name])

    def test_paired_resampling(self):
        cases=[]
        for r in self.fixture:
            q={k:r[k] for k in self.case}
            cases.append(dict(r,**predict(q,self.fitted)))
        store=defaultdict(list)
        compare(cases,("prior","v22","combined"),"test","全部",store)
        descriptive(cases,store)
        fractions(cases,store)
        m={r["method"]:r for r in store["metrics"]}
        self.assertEqual(m["prior"]["within_auc"],.5)
        self.assertAlmostEqual(m["prior"]["loss"],math.log(2))
        self.assertAlmostEqual(m["prior"]["accuracy"],.5)
        self.assertEqual(len(store["journals"]),34)
        self.assertEqual(len(store["categories"]),26)
        self.assertEqual(sum(r["n"] for r in store["calibration"] if r["method"]=="combined"),240)
        d=next(r for r in store["contrasts"] if r["method"]=="combined" and r["reference"]=="v22")
        self.assertEqual(d["venue_gained"]-d["venue_lost"],m["combined"]["first"]-m["v22"]["first"])
        self.assertAlmostEqual(m["combined"]["loss"]-m["v22"]["loss"],d["loss"])
        self.assertTrue(all(0<=r["sensitivity"]<=1 and 0<=r["specificity"]<=1 for r in m.values()))
        with self.assertRaises(ValueError):
            predict(dict(self.case,field="out_of_scope"),self.fitted)

    def test_standalone_prompt(self):
        n,delta=verify_compact(self.fitted)
        self.assertEqual(n,120)
        self.assertLess(delta,1.e-9)
        doc=build(self.fitted)
        score_block=lambda t:t.split("## 一 基本原则")[1].split("## 十四 ")[0]
        self.assertEqual(score_block(doc),score_block(PROMPT.read_text(encoding="utf8")))
        for cat in POOL:
            self.assertEqual(doc.count("\n"+cat+" | F"),1)


if __name__=="__main__":unittest.main()

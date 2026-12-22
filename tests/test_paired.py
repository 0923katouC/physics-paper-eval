"""Mechanical validation uses synthetic labels only until a held-out set is published."""
import unittest
from collections import Counter
import numpy as np
from sklearn.metrics import log_loss,roc_auc_score,balanced_accuracy_score
from paper_eval.catalog import CLASS, JOURNALS, DATA, file_hash, rows
from paired import draw, model
from paired.statistics import bootstrap, medians, auc, comparisons, spread, within_effects
from paired.readers import sequence, anonymous
from paired.prompt import build, ANCHOR, NEW, PUBLISHED
from paired.worksheet import decode
from paired.local import controls,decode as local_decode


class PairedDesign(unittest.TestCase):
    def test_quotas(self):
        archive={(r["year"],r["category"],r["journal"]):int(r["n"]) for r in rows(DATA/"frame_counts.csv")}
        for year,count in (("2020",10),("2023",20)):
            co=Counter()
            cat=Counter()
            sub=Counter()
            used=Counter()
            for arm,field,c,j,n in draw.quota(year):
                used[c,j]+=n
                self.assertLessEqual(used[c,j],archive[year,c,j])
                if arm=="main":
                    co[field,CLASS[j]!="C"]+=n
                    cat[c,CLASS[j]!="C"]+=n
                else:
                    sub[c,j]+=n
            self.assertEqual(set(j for c,j in used),set(JOURNALS))
            self.assertEqual((len(co),set(co.values())),(24,{count}))
            self.assertEqual(len(cat),52)
            for c,_ in cat:self.assertEqual(cat[c,True],cat[c,False])
            self.assertEqual(sum(sub.values()),72 if year=="2020" else 144)

    def test_independent_orders(self):
        a=[r["blind"] for r in rows(draw.TABLE/"masked.csv")]
        self.assertEqual(len(a),936)
        self.assertEqual(len(set(a)),936)
        known=set()
        for arm in draw.BATCHES:
            names=[anonymous(arm,c) for c in sequence(arm,a)]
            self.assertFalse(set(names)&known)
            known.update(names)
            self.assertEqual(len(set(names)),936)

    def test_invariants(self):
        self.assertEqual(file_hash(PUBLISHED),NEW)
        self.assertEqual(ANCHOR.read_text(),build())
        self.assertIn("0.55×I3", build())
        self.assertIn("/ 86.25", build())
        self.assertIn("0.25×S_pub",build())

    def test_format(self):
        a=[dict(row,alias=str(i)) for i,row in enumerate(controls())]
        r=decode("1 O 72,65,78,71,75,82,72 2,3 - 此为结构测试用例，未涉及论文。",a,1)
        self.assertEqual(r["refs"],[2,3])
        for s in ["1 T 65,67 2 - 个数不足不能采用此行", "1 M 66,67,72,78,81,84,91 5 - 索引无效不能采用此行"]:
            self.assertRaises(ValueError,decode,s,a,1)
        self.assertEqual(local_decode('{"证据":"没有充分的正文证据，不能判断。","任务":"弃评","风险":"无"}',a[0])["task"],"X")
        complete='{"证据":"该条仅验证界面和程序格式。","任务":"理论","片段":[3],"S":65,"I2":75,"I3":72,"I4":73,"V":67,"D":69,"P":84,"风险":"无"}'
        self.assertEqual(local_decode(complete,a[0])["values"],[65,75,72,73,67,69,84])
        self.assertRaises(ValueError,local_decode,complete.replace('"I3":72,',''),a[0])


class PairStats(unittest.TestCase):
    def test_monotonic(self):
        q=np.array([60,68,69,70,74,76,76,81])
        y=np.array([0,0,1,0,1,0,1,1],dtype=bool)
        a=model.logistic(q,y)
        b=model.logistic(q*3-150,y)
        np.testing.assert_allclose([model.chance(a,v) for v in q],
                                   [model.chance(b,3*v-150) for v in q],atol=1e-8)
        self.assertLess(spread(q*3-150)["dense_share"],spread(q)["dense_share"])
        self.assertEqual(spread([60,69,70,79,80])["dense_count"],2)

    def test_bootstrap_auc(self):
        q=np.array([1.,1.,1.,3.,5.,7.,9.,9.])
        y=np.array([0,1,1,0,0,0,1,1],dtype=bool)
        w=bootstrap(list(y),101)
        test=auc(y,q,w)
        d=medians(q,w)
        for i,row in enumerate(w):
            x0=np.repeat(q,row)
            y0=np.repeat(y,row)
            self.assertAlmostEqual(test[i],roc_auc_score(y0,x0),places=11)
            self.assertEqual(d[i],np.median(x0))

    def test_classifier(self):
        rng=np.random.default_rng(814)
        sample=[]
        for i in range(40):
            g=i%2
            record=dict(position="B" if g else "C",category=str(i//20),journal="PRL" if g else "PRD",models={})
            for arm in ("old","new","old_rescored","new_rescored"):
                z=rng.uniform(.1,.9)
                record["models"][arm]=dict(p=z,q=70+z*15,prob=dict(PRL=z,PRD=1-z))
            sample.append(record)
        st,ct,series=comparisons(sample,{},{"0":20,"1":20},list(sample[0]["models"]),replicates=15)
        self.assertEqual(len(ct),6)
        prob=[s["models"]["old"]["p"] for s in sample]
        y=[int(r["position"]=="B") for r in sample]
        self.assertAlmostEqual(st[0]["loss"],log_loss(y,prob))
        self.assertAlmostEqual(st[0]["auc"],roc_auc_score(y,prob))
        self.assertAlmostEqual(st[0]["balanced"],balanced_accuracy_score(y,np.array(prob)>=.5))
        for r in within_effects(series,{}):
            self.assertAlmostEqual(r["total"],r["rating"]+r["weight"])


if __name__=="__main__":
    unittest.main()

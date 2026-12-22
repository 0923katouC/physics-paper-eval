import unittest
import numpy as np
from scripts.evaluate import auc_one, cite_order, resample, wilson


class Statistics(unittest.TestCase):
    def test_auc_ties(self):
        self.assertEqual(auc_one([1,0,1,0],[1,1,3,0]),0.875)
        self.assertEqual(auc_one([1,0],[0.25,0.25]),0.5)
        self.assertIsNone(auc_one([0,0],[0,1]))

    def test_resampling(self):
        a=[dict(stratum=k) for k in "abbccccc"]
        v=resample(a)
        self.assertTrue((v[0]==1).all())
        self.assertTrue((v[:,0]==1).all())
        self.assertTrue((v[:,1:3].sum(1)==2).all())
        self.assertTrue((v[:,3:].sum(1)==5).all())

    def test_wilson(self):
        self.assertEqual(wilson(0,0),(None,None))
        self.assertAlmostEqual(wilson(1,1)[0],0.2065493,places=6)

    def test_citation_ties(self):
        d=[dict(year="2024",journal="ApJ",field="Astro",task="实验",
                crossref_type="journal-article",q2=x,cited_by=c)
           for x,c in [(1,0),(1,1),(3,5),(4,4)]]
        r=cite_order(d,"test")[0]
        self.assertEqual((r["ties"],r["same"],r["opposite"]),(1,4,1))

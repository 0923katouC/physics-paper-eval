from collections import Counter
import json
from pathlib import Path
import unittest
from paper_eval.matched import (POOLS,OUT,PATH,PHYS,ASTRO,tokens,logits,softmax)
from paper_eval.registration import registered
from paper_eval.catalog import rows,DATA,RESULTS,JOURNALS


class MatchedTests(unittest.TestCase):
    def test_mapping(self):
        self.assertEqual(registered(["2469-9950","2469-9969"]),"PRB")
        self.assertEqual(registered("2041-8205|2041-8213"),"ApJL")
        self.assertEqual(registered("1538-4357"),"ApJ")
        self.assertEqual(registered([]),"OTHER")
        with self.assertRaises(ValueError):
            registered("1538-4357|2041-8213")

    def test_tokens(self):
        s="PRD PRL JHEP JCAP MNRAS A&A ApJL submitted to Physical Review Letters. Aims: colours of discs, modelling haloes."
        self.assertEqual(tokens(s),["colors","disks","modeling","halos"])

    def test_topic_model(self):
        data=json.loads((OUT/"topics.json").read_text())
        self.assertEqual(sum(sum(d["n"].values()) for d in data.values()),54404)
        self.assertEqual(set(data),set(POOLS))
        forbidden=set("prl prd jhep jcap mnras apj apjl doi arxiv preprint aims methods".split())
        for c,m in data.items():
            self.assertEqual(set(POOLS[c]),set(m["labels"]))
            self.assertFalse(set(m["terms"]) & forbidden)
            prob=softmax(logits(Counter(),m))
            self.assertEqual(set(prob),set(POOLS[c]))
            self.assertAlmostEqual(sum(prob.values()),1)

    def test_025_only(self):
        outcome=PATH/"outcomes.csv"
        if not outcome.exists():
            self.skipTest('post-reveal verification')
        a=list(rows(outcome))
        self.assertTrue(all(r["id"].startswith('25') for r in a))
        sizes=Counter((r["category"],r["journal"]) for r in a)
        for c in POOLS:
            counts={sizes[c,j] for j in POOLS[c]}
            self.assertEqual(len(counts),1)
            self.assertLessEqual(max(counts),12 if c in PHYS else 8)


if __name__=="__main__":
    unittest.main()

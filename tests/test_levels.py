import json
import unittest
import numpy as np
from paper_eval.catalog import file_hash,rows
from paper_eval.score import LEAVES,panel
from levels.design import ARMS,DATA as DEFAULT,DRAFT,SCORES,document
from levels.lock import convert,q
from levels.packets import alias,order
from paired.prompt import OLD,NEW
from paired.journals import matched
from paired.draw import TABLE,OUT


class Levels(unittest.TestCase):
    def test_unchanged_rules(self):
        files=list(rows(DEFAULT/"inputs.csv"))
        self.assertEqual({u["arm"]:u["prompt_sha256"] for u in files},
                         dict(old=OLD,new=NEW,level=file_hash(DRAFT)))
        self.assertEqual(len({u["input_sha256"] for u in files}),3)
        self.assertEqual(file_hash(DRAFT),json.loads((DEFAULT/"draw.json").read_text())["prompt"])
        self.assertEqual(DRAFT.read_text(),document())
        self.assertIn("| 0 | 25 | 45 | 60 | 75 | 90 | 100 |",document())

    def test_codes_and_source_overlap(self):
        base=list(rows(TABLE/"packets.csv"))
        ext=list(rows(DEFAULT/"packets.csv"))
        self.assertEqual(len(ext),720)
        self.assertEqual(len({r["sha256_pdf"] for r in ext}),720)
        for k in ("sha256_pdf","sha256_packet"):
            self.assertEqual(len({r[k] for r in base}&{r[k] for r in ext}),240)
        identifiers=[r["blind"] for r in rows(DEFAULT/"masked.csv")]
        self.assertEqual(len({alias(arm,b) for arm in ARMS for b in identifiers}),2160)
        self.assertEqual(len({tuple(order(a,identifiers)) for a in ARMS}),3)

    def test_grid_and_raw_formula(self):
        self.assertEqual(tuple(convert("level",range(7))),SCORES)
        for i,s in enumerate(SCORES):
            vals=convert("level",[i]*7)
            entry=dict(arm="level",levels=",".join([str(i)]*7),**dict(zip(LEAVES,map(str,vals))))
            self.assertAlmostEqual(q(entry),s)
        self.assertRaises(ValueError,convert,"level",[7]*7)
        self.assertRaises(ValueError,convert,"old",[1,2])
        raw=convert("level",[3,5,6,4,2,4,5])
        desired=(25*60+3.5*90+19.25*100+3.5*75+20*45+13*75+2*90)/86.25
        self.assertAlmostEqual(panel(dict(zip(LEAVES,raw)),"v1"),desired)

    def test_weight_upper_bound(self):
        rng=np.random.default_rng(306)
        for z in rng.integers(0,101,size=(100,7)):
            items=dict(zip(LEAVES,map(int,z)))
            self.assertLessEqual(abs(panel(items,"v2")-panel(items,"v1")),np.ptp(z)*.05265701)

    def test_paper_pairs_ignore_between_category_shift(self):
        d=[]
        for cat,obs in (("a",[10,10,8,12]),("b",[92,94,91,91])):
            for i,x in enumerate(obs):
                d.append(dict(category=cat,journal="PRL" if i<2 else "PRD",
                              old_q=x,new_q=x+25,level_q=x*1.5))
        result,delta=matched(d,"PRL","PRD","test",ARMS)
        self.assertTrue(all(r["pairs"]==8 for r in result))
        self.assertTrue(all(abs(u["auc"]-.75)<1e-10 for u in result))
        self.assertTrue(all(abs(u["auc"])<1e-10 for u in delta))

    def test_previous_concentration(self):
        past=next(r for r in rows(OUT/"previous_concentration.csv") if r["unit"]=="journals" and r["arm"]=="q")
        self.assertEqual((int(past["count"]),int(past["n"])),(29,34))


if __name__=="__main__":
    unittest.main()

"""Offline workflow, unsupported tasks and accidental data changes, without a test label."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from venue.text import load
from venue.use import (worksheet, lock_prediction, lock_review, reveal, save_new,
                       get_json, forecast, digest, file_hash)

EXAMPLE=dict(alias="a45d87",year="2020",items=["Synthetic evidence item "+str(i) for i in range(1,6)])
ROW=dict(alias=EXAMPLE["alias"],task="T",values=[80]*7,refs=[2,5],flag="-",
         note="在给定边界条件下求出一个解析解，未证明唯一性。")


def dummy():
    return dict(shares={"gr-qc":{"PRL":1., "JHEP":.1,"JCAP":.2,"PRD":.5,"CQG":.2}},
         norms=dict(reference=[60.,80.,90.],fields={"引力与相对论":dict(center=[80.]*8,scale=[4.]*8,n=20)}),
         scope=dict(weight=.8),fits={
             k:dict(intercept=0.,coef=[.1]*d,center=[u]*d,scale=[1.]*d) for k,d,u in
             [("v22",1,80.),("raw7",7,80.),("field",1,0.),("scores",8,0.),
              ("topic",2,0.),("combined",10,0.)]})


class Workflow(unittest.TestCase):
    def test_input_and_unsupported(self):
        worksheet(EXAMPLE,ROW)
        for invalid in (dict(ROW,flag="?"),dict(ROW,refs=[0]),dict(ROW,doi="name"),
                        dict(ROW,task="X"),dict(ROW,values=[90]*6),dict(ROW,alias="changed")):
            with self.assertRaises(ValueError):worksheet(EXAMPLE,invalid)
        r=forecast("math-ph",[80]*7)
        self.assertNotIn("methods",r)
        self.assertAlmostEqual(r["q"],80)
        with self.assertRaises(ValueError):forecast("gr-qc",[1.3]*7)
        with self.assertRaises(ValueError):forecast("gr-qc",[80]*7,model=dummy(),pair=["PRL","PRL"])

    def test_topic_and_renormalization(self):
        m=dummy()
        cut=forecast("gr-qc",[80]*7,"published in PRD",model=m)
        self.assertFalse(cut["has_text"])
        self.assertEqual(set(cut["methods"]),{"v22","scores"})
        lex=load()
        text="black compact binary gravitational merger horizon radiation curvature " * 5
        r=forecast("gr-qc",[80]*7,text,model=m,lex=lex,pair=["PRD","PRL"])
        self.assertTrue(r["has_text"])
        a=r["methods"]
        self.assertEqual(a["v22"]["p_AB"],a["scope"]["p_AB"])
        self.assertAlmostEqual(a["v22"]["conditional_pair"]["PRL"],2/3)
        self.assertEqual(a["v22"]["threshold"],"review")
        self.assertAlmostEqual(sum(a["combined"]["candidates"].values()),1.)
        self.assertTrue(forecast("gr-qc",[100]*7,model=m)["outside"])

    def working(self,root):
        d=root/"reader"
        d.mkdir()
        save_new(d/"card.json",EXAMPLE)
        (d/"rubric.txt").write_text("synthetic")
        (d/"guide.txt").write_text("demo")
        save_new(root/"source.json",dict(alias=ROW["alias"],pages=[1,2,3,4,9],
                 rules=file_hash(d/"rubric.txt"),guide=file_hash(d/"guide.txt"),
                 text_digests=[digest(t) for t in EXAMPLE["items"]]))
        save_new(root/"lock.json",{})

    def test_chain(self):
        with TemporaryDirectory() as td, patch("venue.use.OUT",Path(td)), \
               patch("venue.use.weights",return_value=(dummy(),load())):
            p=Path(td)
            self.working(p)
            save_new(p/"submission.json",ROW)
            self.assertEqual(lock_review(p,p/"submission.json")["pages"],[2,9])
            with self.assertRaises(FileExistsError):lock_review(p,p/"submission.json")
            first=lock_prediction(p,"gr-qc")
            self.assertEqual(first["q"],80.)
            with self.assertRaises(FileExistsError):lock_prediction(p,"gr-qc")
            pred=get_json(p/"prediction.json")
            pred["result"]["q"]=90
            (p/"prediction.json").write_text(json.dumps(pred))
            with self.assertRaises(ValueError):reveal(p,"PRL")
            pred["result"]["q"]=80.
            (p/"prediction.json").write_text(json.dumps(pred))
            self.assertEqual(reveal(p,"ApJ")["status"],"outside_set")
            with self.assertRaises(FileExistsError):reveal(p,"PRL")

    def test_abstaining(self):
        with TemporaryDirectory() as td, patch("venue.use.OUT",Path(td)):
            p=Path(td)
            self.working(p)
            save_new(p/"submission.json",dict(ROW,task="X",values=[],refs=[],note="证明仅有摘要，缺少决定性步骤。"))
            lock_review(p,p/"submission.json")
            self.assertTrue(lock_prediction(p,"gr-qc")["abstain"])
            self.assertEqual(reveal(p,"PRL")["status"],"abstained")


if __name__=="__main__":unittest.main()

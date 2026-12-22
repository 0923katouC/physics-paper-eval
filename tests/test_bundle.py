"""Recalculate the single-file prompt's printed equations without using full priors."""
import json
import math
import unittest

from paper_eval.catalog import CLASS, JOURNALS, RESULTS, field
from paper_eval.model import class_prob, predict, pair_predict, rank
from scripts.bundle import FILE, build, historical, paired, parameters


class PortableReference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = json.loads((RESULTS / "fit.json").read_text())
        cls.args = parameters(cls.model)

    def test_copy(self):
        self.assertEqual(build(), FILE.read_text(encoding="utf8"))
        self.assertEqual(len(list(historical(self.model))), 51)
        self.assertEqual(len(list(paired(self.model))), 8)

    def test_group_only(self):
        mu, prior = (list(map(float, self.args[name].split("、"))) for name in ("rawmean", "rawbase"))
        var = float(self.args["rawvar"])
        for q in range(69, 95):
            w = [b * math.exp(-(q - u)**2 / (2 * var)) for u, b in zip(mu, prior)]
            wanted = class_prob(predict(self.model, "gr-qc", q, population=False, arm="score"))
            for k, value in zip("ABC", w):
                self.assertAlmostEqual(value / sum(w), wanted[k], places=7)

    def test_pair(self):
        for name, c, d, *_ in paired(self.model):
            for x in range(69, 95):
                y = 1 / (1 + math.exp(-float(d) * (x - float(c))))
                wanted = pair_predict(self.model, name, x)[name.split("/")[0]]
                self.assertAlmostEqual(y, wanted, places=8)

    def test_conditional_and_open_top_three(self):
        mu = dict(zip("ABC", map(float, self.args["normmean"].split("、"))))
        v = float(self.args["normvar"])
        for cat, n, other, *groups in historical(self.model):
            self.assertGreater(int(n), 0)
            b = dict(zip("ABC", [float(chunk.split()[0]) for chunk in groups]))
            local = dict(s.split("=") for chunk in groups for s in chunk.split()[1:])
            self.assertAlmostEqual(sum(b.values()) + float(other), 1, places=8)
            for q in range(70, 94):
                x = q + dict(Astro=-0.2454022989, GR=0.7487228608, HEP=-0.7227272727).get(field(cat), 0)
                l = {k: math.exp(-(x - m)**2 / (2 * v)) for k, m in mu.items()}
                z = sum(b[k] * l[k] for k in "ABC")
                p = {j: (1-float(other))*float(a)*l[CLASS[j]]/z for j,a in local.items()}
                target = predict(self.model, cat, q)
                cond = class_prob(target)
                self.assertEqual(rank(p), rank({j:target[j] for j in JOURNALS}), (q,cat))
                for k in "ABC":
                    self.assertAlmostEqual(b[k] * l[k] / z, cond[k], places=7)
                for j in p:
                    self.assertAlmostEqual(p[j], target[j], places=7)


if __name__ == "__main__":
    unittest.main()

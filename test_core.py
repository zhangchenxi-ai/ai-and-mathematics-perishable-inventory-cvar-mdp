# -*- coding: utf-8 -*-
"""核心单元测试（标准库 unittest，无第三方依赖）。

运行：python -m unittest test_core -v
覆盖：报童退化、alpha=0 退化、精确反例复算、命题 4。
"""
import unittest
from fractions import Fraction as F

from solver import cvar, solve_l1_newsvendor
from model import Config
from experiments import run_case
from final_studies import exact_solve, _witness, DEMANDS


class TestProp1Newsvendor(unittest.TestCase):
    def test_l1_optimal_order(self):
        """L=1 退化为报童：b=8、v=5、c=1 时 lambda=2/4/6 的最优订货为 2/4/6。"""
        got = []
        for lam in (2.0, 4.0, 6.0):
            cfg = Config(L=1, N=10, lam=lam, p=(1.0,), b=8, h=1, v=5,
                         c=1, alpha=0, T=1)
            got.append(solve_l1_newsvendor(cfg)["y_star"])
        self.assertEqual(got, [2, 4, 6])


class TestProp2Alpha0(unittest.TestCase):
    def test_cvar_equals_expectation(self):
        """alpha=0 时 CVaR 应等于期望。"""
        vals = [1.0, 5.0, 9.0]
        probs = [0.2, 0.5, 0.3]
        expect = sum(v * p for v, p in zip(vals, probs))
        self.assertAlmostEqual(cvar(vals, probs, 0.0), expect, places=12)

    def test_cvar_no_less_than_expectation(self):
        """CVaR 不小于期望（凸风险度量的基本性质）。"""
        vals = [0.0, 10.0, 20.0]
        probs = [0.6, 0.3, 0.1]
        expect = sum(v * p for v, p in zip(vals, probs))
        self.assertGreaterEqual(cvar(vals, probs, 0.9), expect - 1e-12)


class TestProp3Counterexample(unittest.TestCase):
    def test_exact_counterexample(self):
        """N=6、T=3、有理需求、p=(1/50,1/2) 时应找到同总库存不同订货。"""
        _, policies = exact_solve(6, 3, F(1, 50), F(1, 2), F(5), F(1), F(2),
                                  DEMANDS["D4"])
        w = _witness(policies[0])
        self.assertIsNotNone(w, "预期出现反例，但没有找到")
        self.assertEqual(w[0], 3)
        pol = policies[0]
        self.assertEqual(pol[(0, 2, 1)], 2)
        self.assertEqual(pol[(0, 3, 0)], 1)


class TestProp4SinglePeriod(unittest.TestCase):
    def test_single_period_strong_holds(self):
        """T=1 且 p1=0 时，强 base-stock 应成立（命题 4）。"""
        for L in (2, 3):
            pc = (0.0,) + (0.2,) * (L - 1)
            for b, h, v in ((8.0, 1.0, 5.0), (2.0, 1.0, 1.0)):
                r = run_case(L=L, N=10, lam=4.0, p=pc, b=b, h=h, v=v,
                             alpha=0.0, T=1)
                st = r["structure"]
                self.assertTrue(st["weak_ok_all"], f"L={L} b={b} 弱单调失效")
                self.assertTrue(st["strong_ok_all"], f"L={L} b={b} 强判据失效")


class TestAgentSafety(unittest.TestCase):
    def test_reconcile_blocks_fake_number(self):
        """回答里出现工具没给出的数值时，对账应报错。"""
        from agent.verify import reconcile
        obs = [{"tool": "structure_check",
                "result": {"V0": 58.443519, "n_states": 66}}]
        ok = reconcile("空库存期望成本 V0=58.444。", obs)
        bad = reconcile("空库存期望成本 V0=60.123。", obs)
        self.assertTrue(ok["ok"], ok)
        self.assertFalse(bad["ok"], bad)
        self.assertIn("60.123", bad["unknown"])

    def test_minimize_returns_structure(self):
        """最小反例工具应返回可用的结构（是否找到取决于参数）。"""
        from agent.research import minimize_counterexample
        out = minimize_counterexample({"L": 3, "N": 6, "T": 2,
                                       "p": [0.02, 0.10, 0.30],
                                       "b": 5, "v": 2})
        self.assertIn("claim_id", out)
        self.assertIn("conclusion", out)
        self.assertIn("scan", out)

    def test_auto_research_alpha_topic(self):
        """自动研究循环应给出 α 扫描结果与结论。"""
        from agent.research import auto_research
        out = auto_research({"topic": "alpha_effect", "L": 2, "N": 8, "T": 4,
                             "p": [0.05, 0.25], "b": 8, "v": 5})
        self.assertEqual(len(out["grid"]), 10)
        self.assertIn("conclusion", out)
        self.assertIn("claim_id", out)


if __name__ == "__main__":
    unittest.main()

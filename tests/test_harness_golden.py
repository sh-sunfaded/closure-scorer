"""(T7) 黄金検収ハーネスと予備実測の再現の証明テスト。(SPEC)第6節(T7)。

ハーネス(道具)の自己検査と、予備実測プロトコル(同族歪み+実アフィン、乱数種123・倍率0.1・
漸近段4段・反復800・(λ)0/0.01/0.1)の黄金値との完全一致を検査する。
正本側との値ごとの比較は縮小プロトコルで常時、フルプロトコルは環境変数
(CLOSURE_SCORER_FULL)=1のときだけ走らせる((SPEC)第5節の割り切り)。
"""
import importlib.util
import json
import os
import pathlib
import tempfile
import unittest

from closure_scorer import harness as H

import _closure_probe

REPO = pathlib.Path(__file__).resolve().parent.parent
FULL = os.environ.get("CLOSURE_SCORER_FULL") == "1"


def setUpModule():
    _closure_probe.require()


def _load_preflight():
    """(scripts/golden_preflight.py)を顧客設定として読み込む(黄金値の正本)。"""
    path = REPO / "scripts" / "golden_preflight.py"
    spec = importlib.util.spec_from_file_location("golden_preflight", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestHarnessTool(unittest.TestCase):
    """道具の自己検査((一致)・(不一致)・(負のゼロ)・((JSON)報告))。"""

    def test_ok_when_equal(self):
        h = H.GoldenHarness()
        h.add("同値", lambda: {"a": 1.5, "b": 3}, expected={"a": 1.5})
        results = h.run()
        self.assertTrue(results[0].ok)
        self.assertEqual(results[0].diffs, [])

    def test_golden_value_mismatch_detected(self):
        h = H.GoldenHarness()
        h.add("黄金差", lambda: {"a": 1.5}, expected={"a": 1.5000000000000002})
        result = h.run()[0]
        self.assertFalse(result.ok)
        self.assertEqual(result.diffs[0]["kind"], "golden:value")

    def test_golden_missing_key_detected(self):
        h = H.GoldenHarness()
        h.add("黄金欠", lambda: {"a": 1.5}, expected={"b": 2.5})
        result = h.run()[0]
        self.assertFalse(result.ok)
        self.assertEqual(result.diffs[0]["kind"], "golden:missing")

    def test_reference_detects_negative_zero(self):
        """(-0.0)と(0.0)は(bit)が違うので不一致として拾う。"""
        h = H.GoldenHarness()
        h.add("負の零", lambda: {"a": -0.0}, reference=lambda: {"a": 0.0})
        result = h.run()[0]
        self.assertFalse(result.ok)
        self.assertEqual(result.diffs[0]["kind"], "reference:value")

    def test_reference_extra_key_detected(self):
        h = H.GoldenHarness()
        h.add("余分", lambda: {"a": 1.0, "b": 2.0}, reference=lambda: {"a": 1.0})
        result = h.run()[0]
        self.assertFalse(result.ok)
        self.assertEqual(result.diffs[0]["kind"], "reference:extra")

    def test_report_json(self):
        h = H.GoldenHarness()
        h.add("同値", lambda: {"a": 1.5}, expected={"a": 1.5})
        results = h.run()
        report = json.loads(H.to_json(h.report(results)))
        self.assertTrue(report["ok"])
        self.assertEqual(report["cases"][0]["name"], "同値")
        self.assertEqual(report["cases"][0]["observed"], {"a": 1.5})

    def test_only_filter(self):
        h = H.GoldenHarness()
        h.add("甲", lambda: {"a": 1.0})
        h.add("乙", lambda: {"b": 2.0})
        results = h.run(only=["乙"])
        self.assertEqual([r.name for r in results], ["乙"])


class TestPreflightGolden(unittest.TestCase):
    """本丸黄金: 予備実測プロトコルの再現。"""

    @classmethod
    def setUpClass(cls):
        cls.preflight = _load_preflight()

    def test_full_protocol_golden_values(self):
        """反復800・標本40掛ける30 の高速側が黄金値と完全一致する。"""
        golden = self.preflight.GOLDEN
        harness = self.preflight.build_harness(iters=self.preflight.ITERS)
        results = harness.run()
        for result in results:
            self.assertTrue(result.ok, msg=H.summary([result]))
        observed = results[0].observed
        # 観察点((SPEC)第6節(T7)の数値をそのまま突き合わせる)。
        self.assertEqual(observed["identity_cons_max"], self.preflight.GOLDEN_IDENTITY_CONS_MAX)
        self.assertEqual(observed["identity_cons_max"], 0.125046)
        matched = 0
        for rung in self.preflight.GOLDEN_RUNGS:
            self.assertEqual(observed[f"{rung}/lam0.0/opt_cons_max"], golden[rung]["opt_cons_max"])
            self.assertEqual(observed[f"{rung}/lam0.0/accepts"], golden[rung]["accepts"])
            self.assertEqual(observed[f"{rung}/lam1.0/accepts"], 0)
            self.assertEqual(observed[f"{rung}/lam1.0/penalty"], 0.0)
            matched += 1
        self.assertEqual(matched, len(self.preflight.GOLDEN_RUNGS))
        self.assertEqual(golden["hidden192"], {"opt_cons_max": 0.06775, "accepts": 23})
        self.assertEqual(golden["hidden384"], {"opt_cons_max": 0.066451, "accepts": 24})
        self.assertEqual(golden["hidden96x2"], {"opt_cons_max": 0.083079, "accepts": 9})
        self.assertEqual(golden["hidden192x2"], {"opt_cons_max": 0.086685, "accepts": 12})

    def test_reduced_protocol_matches_reference(self):
        """縮小プロトコル(掃引角2・標本5掛ける4・反復50)で正本と値ごとに一致する。"""
        harness = self.preflight.build_harness(
            iters=50,
            thetas=(0.05, 0.2),
            rungs=self.preflight.GOLDEN_RUNGS[:2],
            lambdas=(0.0,),
            opt_n_x=5,
            opt_n_g=4,
            with_reference=True,
        )
        results = harness.run()
        for result in results:
            self.assertTrue(result.ok, msg=H.summary([result]))
            self.assertIsNotNone(result.reference)

    @unittest.skipUnless(FULL, "(CLOSURE_SCORER_FULL)=1のときだけ走る(正本側は数分かかる)")
    def test_full_protocol_matches_reference(self):
        """フルプロトコルで正本と値ごとに一致する((SPEC)第5節の(workflow_dispatch)相当)。"""
        harness = self.preflight.build_harness(iters=self.preflight.ITERS, with_reference=True)
        results = harness.run()
        for result in results:
            self.assertTrue(result.ok, msg=H.summary([result]))

    def test_script_runs_and_writes_json(self):
        """(scripts/golden_preflight.py)が1コマンドで回り、報告(JSON)を出す。"""
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "preflight.json")
            code = self.preflight.main(
                ["golden_preflight.py", "--iters", "2", "--lambdas", "0", "--rungs", "hidden192",
                 "--json", path]
            )
            self.assertEqual(code, 0)
            with open(path, encoding="utf-8") as fh:
                report = json.load(fh)
            self.assertTrue(report["ok"])
            self.assertEqual(report["cases"][0]["name"], "予備実測の再現")


if __name__ == "__main__":
    unittest.main()

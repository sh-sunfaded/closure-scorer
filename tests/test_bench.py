"""(T8) 性能ゲートの証明テスト。(SPEC)第6節(T8)。

部品スコア評価の壁時間で10倍以上をゲートとする(条件は(hidden384)・反復800・標本40掛ける30)。
ゲートが実際に不合格を返すことも検査する(空の計測で合格してしまう道具にしない)。
駆動全体の倍率と値の一致は参考項目として検査する。
"""
import json
import os
import pathlib
import tempfile
import unittest

import _closure_probe

REPO = pathlib.Path(__file__).resolve().parent.parent
GATE = 10.0
SMALL_CALLS = 5


def setUpModule():
    _closure_probe.require()


def _load_bench():
    import importlib.util

    path = REPO / "scripts" / "bench.py"
    spec = importlib.util.spec_from_file_location("bench", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestPerformanceGate(unittest.TestCase):
    """10倍ゲート(部品スコア評価の壁時間)。"""

    @classmethod
    def setUpClass(cls):
        cls.bench = _load_bench()

    def test_component_ratio(self):
        """部品スコア評価が正本の10倍以上(条件は(hidden384))。"""
        result = self.bench.measure_score_component(rung="hidden384", calls=SMALL_CALLS)
        self.assertEqual(result["rung"], "hidden384")
        self.assertEqual(result["calls"], SMALL_CALLS)
        self.assertGreaterEqual(result["ratio"], GATE, msg=f"倍率が足りない: {result}")

    def test_driver_ratio_and_values(self):
        """駆動全体でも10倍以上で、値は正本と一致する(参考項目)。"""
        result = self.bench.measure_driver(rung="hidden192", iters=5)
        self.assertGreaterEqual(result["ratio"], GATE, msg=f"倍率が足りない: {result}")
        self.assertTrue(result["values_identical"])

    def test_gate_rejects_when_threshold_is_absurd(self):
        """ゲートは不合格を返せる(合格を返すだけの道具にしない)。"""
        code = self.bench.main(
            ["bench.py", "--component-only", "--calls", "2", "--gate", "1000000"]
        )
        self.assertEqual(code, 1)

    def test_main_writes_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bench.json")
            code = self.bench.main(
                ["bench.py", "--component-only", "--calls", "2", "--gate", "1", "--json", path]
            )
            self.assertEqual(code, 0)
            with open(path, encoding="utf-8") as fh:
                report = json.load(fh)
            self.assertTrue(report["ok"])
            self.assertGreaterEqual(report["component"]["ratio"], 1.0)


if __name__ == "__main__":
    unittest.main()

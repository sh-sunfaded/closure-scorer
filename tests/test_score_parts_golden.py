"""(T3) スコア部品(一貫性・較正比・中央値)の証明テスト。(SPEC)第6節(T3)。

(closure_probe.capacity)の2関数と(statistics.median)に(byte)列まで一致することを検査する。
偶数個・奇数個・同一値を含む中央値、較正比の分母を掃引角ごとに1回だけ計算して同一(bit)を
再利用できること、恒等距離(罰項)の一致も検査する。
"""
import random
import statistics
import struct
import unittest

import closure_scorer
from closure_scorer import layers

import _closure_probe

SEEDS = (5, 271828, 123456789, 20261204)
CASES = 100
SIZES = (1, 2, 3, 4, 5, 7, 39, 40)
THETAS = (0.05, 0.1, 0.2, 0.4)


def setUpModule():
    _closure_probe.require()


def _pack(vals) -> bytes:
    return struct.pack("<%dd" % len(vals), *[float(v) for v in vals])


def _pack1(val) -> bytes:
    return struct.pack("<d", float(val))


def _deltas(rng: random.Random, n: int):
    """輸送の並び(単位四元数に近い値)を作る。"""
    out = []
    for _ in range(n):
        q = tuple(rng.gauss(0.0, 1.0) for _ in range(4))
        out.append(closure_scorer.normalize(q))
    return out


class TestMedian(unittest.TestCase):
    """(statistics.median)の意味論。"""

    def test_median_bits(self):
        matched = 0
        for seed in SEEDS:
            rng = random.Random(seed)
            for _ in range(CASES):
                n = rng.choice(SIZES)
                vals = [rng.gauss(0.0, 1.0) for _ in range(n)]
                self.assertEqual(_pack1(closure_scorer.median(vals)), _pack1(statistics.median(vals)))
                matched += 1
        self.assertEqual(matched, len(SEEDS) * CASES)

    def test_median_even_uses_mean_of_middle(self):
        vals = [4.0, 1.0, 3.0, 2.0]
        self.assertEqual(_pack1(closure_scorer.median(vals)), _pack1((2.0 + 3.0) / 2.0))
        self.assertEqual(_pack1(closure_scorer.median(vals)), _pack1(statistics.median(vals)))

    def test_median_identical_values(self):
        vals = [0.125] * 40
        self.assertEqual(_pack1(closure_scorer.median(vals)), _pack1(statistics.median(vals)))
        one = [0.125] * 39
        self.assertEqual(_pack1(closure_scorer.median(one)), _pack1(statistics.median(one)))

    def test_median_empty_raises(self):
        with self.assertRaises(ValueError):
            closure_scorer.median([])


class TestConsistencyGolden(unittest.TestCase):
    """正本(capacity._consistency_of)との(bit)一致。"""

    def test_consistency_bits(self):
        from closure_probe.capacity import _consistency_of as ref

        matched = 0
        for seed in SEEDS:
            rng = random.Random(seed)
            for _ in range(CASES):
                deltas = _deltas(rng, rng.choice(SIZES))
                self.assertEqual(_pack1(closure_scorer.consistency_of(deltas)), _pack1(ref(deltas)))
                matched += 1
        self.assertEqual(matched, len(SEEDS) * CASES)

    def test_consistency_identical_deltas(self):
        from closure_probe.capacity import _consistency_of as ref

        d = [(0.6, 0.8, 0.0, 0.0)] * 40
        self.assertEqual(_pack1(closure_scorer.consistency_of(d)), _pack1(ref(d)))

    def test_consistency_empty_raises(self):
        with self.assertRaises(ValueError):
            closure_scorer.consistency_of([])


class TestNontrivGolden(unittest.TestCase):
    """正本(capacity._nontriv_ratio)との(bit)一致。"""

    def test_nontriv_bits(self):
        from closure_probe.capacity import _nontriv_ratio as ref

        matched = 0
        for seed in SEEDS:
            rng = random.Random(seed)
            for _ in range(CASES):
                deltas = _deltas(rng, rng.choice(SIZES))
                theta = rng.choice(THETAS)
                self.assertEqual(
                    _pack1(closure_scorer.nontriv_ratio(deltas, theta)),
                    _pack1(ref(deltas, theta)),
                )
                matched += 1
        self.assertEqual(matched, len(SEEDS) * CASES)

    def test_calib_denom_reuse(self):
        """分母は掃引角ごとに1回だけ計算し、毎回同一(bit)を使い回せる。"""
        import math

        denoms = {}
        for theta in THETAS:
            d = closure_scorer.calib_denom(theta)
            self.assertEqual(_pack1(d), _pack1(2.0 * math.sin(theta / 4.0) + 1e-9))
            denoms[theta] = d
        rng = random.Random(8080)
        for _ in range(50):
            deltas = _deltas(rng, 5)
            for theta in THETAS:
                t = closure_scorer.qmean(deltas)
                reuse = closure_scorer.qdist(t, (1.0, 0.0, 0.0, 0.0)) / denoms[theta]
                self.assertEqual(_pack1(closure_scorer.nontriv_ratio(deltas, theta)), _pack1(reuse))


class TestIdentityDistance(unittest.TestCase):
    """罰項の恒等距離((rungs.identity_distance))。"""

    def test_distance_bits(self):
        from closure_probe.rungs import identity_distance as ref

        matched = 0
        for rung in layers.RUNGS:
            pid = layers.identity_params(rung)
            rng = random.Random(f"penalty:{rung}")
            for _ in range(CASES):
                params = tuple(p + rng.gauss(0.0, 0.5) for p in pid)
                self.assertEqual(
                    _pack1(closure_scorer.identity_distance(params, pid)),
                    _pack1(ref(rung, params)),
                    msg=f"{rung} の恒等距離が一致しない",
                )
                matched += 1
        self.assertEqual(matched, len(layers.RUNGS) * CASES)

    def test_zero_at_identity(self):
        for rung in layers.RUNGS:
            pid = layers.identity_params(rung)
            self.assertEqual(_pack1(closure_scorer.identity_distance(pid, pid)), _pack1(0.0))


if __name__ == "__main__":
    unittest.main()

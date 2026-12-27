"""(T1) 四元数コア(L0)の証明テスト。(SPEC)第6節(T1)。

乱数4組(種固定)100件で(closure_probe.quat)と(struct.pack)の(byte)列まで完全一致することを
検査する。あわせて恒等・零ノルム((ValueError)の昇格)・(-0.0)の素通しを検査する。
"""
import random
import struct
import unittest

import closure_scorer
import _closure_probe

SEEDS = (11, 424242, 987654321, 20261204)
CASES_PER_SEED = 100
MEAN_LEN = 5


def setUpModule():
    _closure_probe.require()


def _pack(vals) -> bytes:
    return struct.pack("<%dd" % len(vals), *[float(v) for v in vals])


def _as_tuple(vals) -> tuple:
    return tuple(float(v) for v in vals)


def _random_quats(seed: int, n: int):
    """種固定で(n)件の四元数対と平均用の並びを作る。"""
    rng = random.Random(seed)
    cases = []
    for _ in range(n):
        a = _as_tuple(rng.gauss(0.0, 1.0) for _ in range(4))
        b = _as_tuple(rng.gauss(0.0, 1.0) for _ in range(4))
        mean = [_as_tuple(rng.gauss(0.0, 1.0) for _ in range(4)) for _ in range(MEAN_LEN)]
        cases.append((a, b, mean))
    return cases


class TestQuatGolden(unittest.TestCase):
    """正本(closure_probe.quat)との(bit)一致。"""

    def test_qmul_bits(self):
        from closure_probe.quat import qmul as ref

        matched = 0
        for seed in SEEDS:
            for a, b, _ in _random_quats(seed, CASES_PER_SEED):
                self.assertEqual(_pack(closure_scorer.qmul(a, b)), _pack(ref(a, b)))
                matched += 1
        self.assertEqual(matched, len(SEEDS) * CASES_PER_SEED)

    def test_qconj_bits(self):
        from closure_probe.quat import qconj as ref

        matched = 0
        for seed in SEEDS:
            for a, _, _ in _random_quats(seed, CASES_PER_SEED):
                self.assertEqual(_pack(closure_scorer.qconj(a)), _pack(ref(a)))
                matched += 1
        self.assertEqual(matched, len(SEEDS) * CASES_PER_SEED)

    def test_qnorm_bits(self):
        from closure_probe.quat import qnorm as ref

        matched = 0
        for seed in SEEDS:
            for a, b, _ in _random_quats(seed, CASES_PER_SEED):
                self.assertEqual(_pack([closure_scorer.qnorm(a)]), _pack([ref(a)]))
                self.assertEqual(_pack([closure_scorer.qnorm(b)]), _pack([ref(b)]))
                matched += 1
        self.assertEqual(matched, len(SEEDS) * CASES_PER_SEED)

    def test_qinv_bits(self):
        from closure_probe.quat import qinv as ref

        matched = 0
        for seed in SEEDS:
            for a, _, _ in _random_quats(seed, CASES_PER_SEED):
                self.assertEqual(_pack(closure_scorer.qinv(a)), _pack(ref(a)))
                matched += 1
        self.assertEqual(matched, len(SEEDS) * CASES_PER_SEED)

    def test_qdist_bits(self):
        from closure_probe.quat import qdist as ref

        matched = 0
        for seed in SEEDS:
            for a, b, _ in _random_quats(seed, CASES_PER_SEED):
                self.assertEqual(_pack([closure_scorer.qdist(a, b)]), _pack([ref(a, b)]))
                matched += 1
        self.assertEqual(matched, len(SEEDS) * CASES_PER_SEED)

    def test_normalize_bits(self):
        from closure_probe.quat import normalize as ref

        matched = 0
        for seed in SEEDS:
            for a, _, _ in _random_quats(seed, CASES_PER_SEED):
                self.assertEqual(_pack(closure_scorer.normalize(a)), _pack(ref(a)))
                matched += 1
        self.assertEqual(matched, len(SEEDS) * CASES_PER_SEED)

    def test_qmean_bits(self):
        from closure_probe.quat import qmean as ref

        matched = 0
        for seed in SEEDS:
            for _, _, mean in _random_quats(seed, CASES_PER_SEED):
                self.assertEqual(_pack(closure_scorer.qmean(mean)), _pack(ref(mean)))
                matched += 1
        self.assertEqual(matched, len(SEEDS) * CASES_PER_SEED)


class TestSumFloats(unittest.TestCase):
    """(sum)の浮動小数の畳み込みの(bit)一致(補償和の意味論)。"""

    def test_sum_floats_bits(self):
        matched = 0
        for seed in SEEDS:
            rng = random.Random(seed)
            for _ in range(CASES_PER_SEED):
                n = rng.choice([1, 2, 3, 4, 5, 40, 384])
                vals = [rng.gauss(0.0, 1.0) * 10.0 ** rng.randint(-8, 8) for _ in range(n)]
                self.assertEqual(_pack([closure_scorer.sum_floats(vals)]), _pack([sum(vals)]))
                matched += 1
        self.assertEqual(matched, len(SEEDS) * CASES_PER_SEED)


class TestQuatIdentity(unittest.TestCase):
    """恒等・零ノルム・(-0.0)の意味論。"""

    E = (1.0, 0.0, 0.0, 0.0)

    def test_identity_mul(self):
        q = (0.123, -0.456, 0.789, -0.321)
        self.assertEqual(_pack(closure_scorer.qmul(self.E, q)), _pack(q))
        self.assertEqual(_pack(closure_scorer.qmul(q, self.E)), _pack(q))
        self.assertEqual(_pack(closure_scorer.qmul(self.E, self.E)), _pack(self.E))

    def test_normalize_zero_raises(self):
        with self.assertRaises(ValueError):
            closure_scorer.normalize((0.0, 0.0, 0.0, 0.0))
        with self.assertRaises(ValueError):
            closure_scorer.normalize((0.0, -0.0, 0.0, -0.0))

    def test_qmean_zero_raises(self):
        with self.assertRaises(ValueError):
            closure_scorer.qmean([])
        with self.assertRaises(ValueError):
            closure_scorer.qmean([(0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 0.0)])

    def test_negative_zero_passes_through(self):
        from closure_probe.quat import normalize as ref

        q = (1.0, -0.0, 0.0, -0.0)
        got = closure_scorer.normalize(q)
        self.assertEqual(_pack(got), _pack(ref(q)))
        self.assertEqual(struct.pack("<d", got[1]), struct.pack("<d", -0.0))
        self.assertEqual(struct.pack("<d", got[3]), struct.pack("<d", -0.0))

    def test_negative_zero_mul_and_norm(self):
        from closure_probe.quat import qmul as ref_mul
        from closure_probe.quat import qnorm as ref_norm

        q = (-0.0, 0.0, -0.0, 0.0)
        r = (1.0, -1.0, 2.0, -2.0)
        self.assertEqual(_pack(closure_scorer.qmul(q, r)), _pack(ref_mul(q, r)))
        self.assertEqual(_pack([closure_scorer.qnorm(q)]), _pack([ref_norm(q)]))
        self.assertEqual(struct.pack("<d", closure_scorer.qnorm(q)), struct.pack("<d", 0.0))

    def test_qinv_matches_conj_over_n2(self):
        q = (0.5, -1.5, 0.25, 3.0)
        n2 = q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]
        expect = (q[0] / n2, -q[1] / n2, -q[2] / n2, -q[3] / n2)
        self.assertEqual(_pack(closure_scorer.qinv(q)), _pack(expect))


if __name__ == "__main__":
    unittest.main()

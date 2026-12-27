"""(T4) スコア評価器とキャッシュの取り込みの証明テスト。(SPEC)第6節(T4)。

縮小キャッシュ(掃引角2・標本5掛ける4)で(closure_probe.rungs)の(score)閉包と、乱数提案200件を全11段と
(λ)0/0.01/0.1の組について((score)・(cons_max)・(ratio_min))が(byte)列まで一致することを検査する。
ゼロノルム提案のスキップ意味論((ValueError))とプロトコル定数のピン留めも検査する。
"""
import math
import random
import struct
import unittest

import closure_scorer
from closure_scorer import layers, closure_probe_adapter
from closure_scorer.closure_probe_adapter import GaugeScorer

import _closure_probe

THETAS = (0.05, 0.2)
OPT_N_X = 5
OPT_N_G = 4
CACHE_SEED = 31337
PROPOSALS = 200
LAMBDAS = (0.0, 0.01, 0.1)
STEPS = (0.02, 0.15, 0.6)


def setUpModule():
    _closure_probe.require()


def _pack3(vals) -> bytes:
    return struct.pack("<3d", *[float(v) for v in vals])


def distorted_subject(seed: int = 123, scale: float = 0.1):
    """既知の同族歪み(実アフィン)を施した被験体(予備実測と同じ作り)。"""
    from closure_probe.rungs import identity_params, make_kappa
    from closure_probe.subjects import ExactProductSubject

    rng = random.Random(seed)
    params = tuple(p + rng.gauss(0.0, scale) for p in identity_params("affine20"))
    kappa = make_kappa("affine20", params)
    base = ExactProductSubject()

    def subject(x):
        return kappa(tuple(base(x)))

    return subject


def reduced_cache():
    from closure_probe.rungs import build_opt_cache

    return build_opt_cache(
        distorted_subject(), thetas=THETAS, opt_n_x=OPT_N_X, opt_n_g=OPT_N_G, seed=CACHE_SEED, mode="product"
    )


def proposals(rung: str, count: int):
    """恒等の近傍から段階的に歩幅を変えた乱数提案(高いスコアの提案も混ぜる)。"""
    rng = random.Random(f"proposals:{rung}")
    pid = layers.identity_params(rung)
    out = []
    for i in range(count):
        step = STEPS[i % len(STEPS)]
        out.append(tuple(p + rng.gauss(0.0, step) for p in pid))
    return out


def reference_score(rung: str, lam: float, cache: dict, thetas, params):
    """正本の(score)閉包と同じ意味論((rungs.high_optimize)の(score)の写し)。"""
    from closure_probe.rungs import _score_parts, identity_distance, make_kappa
    from closure_probe.verdict import NONTRIVIAL_RATIO_FLOOR as FLOOR

    kappa = make_kappa(rung, params)
    # 正本((案(A))以降)の(_score_parts)は3値目に早期棄却の有無を返す。
    # ここは(best)を渡さない完全評価なので、その値は常に(False)。
    cons_max, ratio_min, _ = _score_parts(kappa, cache, thetas)
    if ratio_min < FLOOR:
        return (math.inf, cons_max, ratio_min)
    pen = identity_distance(rung, params)
    return (cons_max + lam * pen, cons_max, ratio_min)


class TestScorerGolden(unittest.TestCase):
    """正本の(score)閉包との(bit)一致。"""

    @classmethod
    def setUpClass(cls):
        cls.cache = reduced_cache()

    def test_score_bits(self):
        matched = 0
        inf_seen = 0
        for rung in layers.RUNGS:
            props = proposals(rung, PROPOSALS)
            for lam in LAMBDAS:
                scorer = GaugeScorer(rung=rung, lam=lam, thetas=THETAS, cache=self.cache)
                for params in props:
                    expect = reference_score(rung, lam, self.cache, THETAS, params)
                    got = scorer.score(params)
                    self.assertEqual(_pack3(got), _pack3(expect), msg=f"{rung} lambda={lam} で不一致")
                    if expect[0] == math.inf:
                        inf_seen += 1
                    matched += 1
        self.assertEqual(matched, len(layers.RUNGS) * len(LAMBDAS) * PROPOSALS)
        self.assertGreater(inf_seen, 0, msg="較正比ガードが働く提案が検査に含まれていない")

    def test_identity_proposal(self):
        for rung in layers.RUNGS:
            pid = layers.identity_params(rung)
            for lam in LAMBDAS:
                scorer = GaugeScorer(rung=rung, lam=lam, thetas=THETAS, cache=self.cache)
                expect = reference_score(rung, lam, self.cache, THETAS, pid)
                self.assertEqual(_pack3(scorer.score(pid)), _pack3(expect))

    def test_zero_norm_proposal_raises(self):
        zero = (0.0,) * 24
        scorer = GaugeScorer(rung="hidden24", lam=0.0, thetas=THETAS, cache=self.cache)
        with self.assertRaises(ValueError):
            scorer.score(zero)
        scorer20 = GaugeScorer(rung="affine20", lam=0.0, thetas=THETAS, cache=self.cache)
        with self.assertRaises(ValueError):
            scorer20.score((0.0,) * 20)

    def test_thetas_default_from_cache(self):
        """掃引角を渡さない場合はキャッシュの鍵の昇順((rungs.high_optimize)と同じ)。"""
        scorer = GaugeScorer(rung="hidden24", lam=0.0, cache=self.cache)
        self.assertEqual(scorer.thetas, tuple(sorted(float(t) for t in self.cache)))
        pid = layers.identity_params("hidden24")
        expect = reference_score("hidden24", 0.0, self.cache, scorer.thetas, pid)
        self.assertEqual(_pack3(scorer.score(pid)), _pack3(expect))

    def test_cache_flat_shape(self):
        """平坦化の形: 掃引角と群と対の積に、2四元数と4成分を掛けた数。"""
        scorer = GaugeScorer(rung="hidden24", lam=0.0, thetas=THETAS, cache=self.cache)
        groups = sum(len(self.cache[t]) for t in THETAS)
        self.assertEqual(scorer.n_pairs, OPT_N_X)
        self.assertEqual(scorer.n_values, groups * OPT_N_X * 2 * 4)


class TestPinnedConstants(unittest.TestCase):
    """プロトコル定数のピン留め((L2)と(_core)の一致)。"""

    def test_pinned_values_match_reference(self):
        from closure_probe.capacity import SIGMA_FLOOR, SIGMA_HALFLIFE
        from closure_probe.measure import DEFAULT_THETAS as REF_THETAS
        from closure_probe.measure import EPS as REF_EPS
        from closure_probe.verdict import NONTRIVIAL_RATIO_FLOOR as REF_FLOOR

        self.assertEqual(closure_probe_adapter.EPS, REF_EPS)
        self.assertEqual(tuple(closure_probe_adapter.DEFAULT_THETAS), tuple(REF_THETAS))
        self.assertEqual(closure_probe_adapter.NONTRIVIAL_RATIO_FLOOR, REF_FLOOR)
        self.assertEqual(closure_probe_adapter.SIGMA_FLOOR, SIGMA_FLOOR)
        self.assertEqual(closure_probe_adapter.SIGMA_HALFLIFE, SIGMA_HALFLIFE)

    def test_core_floor_matches_pin(self):
        from closure_scorer import _core

        self.assertEqual(_core.ratio_floor(), closure_probe_adapter.NONTRIVIAL_RATIO_FLOOR)


if __name__ == "__main__":
    unittest.main()

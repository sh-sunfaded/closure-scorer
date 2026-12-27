"""(T6) 駆動(high_optimize_fast)の証明テスト。(SPEC)第6節(T6)。

縮小プロトコル(掃引角2・標本5掛ける4・反復50)で全11段と(λ)0/0.1について、
((closure_probe.rungs.high_optimize))の((params)・(accepts)・(opt_score)・(penalty))が完全一致することを
検査する。丸め前の生値の一致も別項目で検査する。キャッシュを渡さない経路((build_opt_cache)
の写し)も突き合わせる。(action)モードの標本が使う(rand_pure_unit)は単体でも(bit)比較し、
(action)モードのキャッシュ構築も(product)と同じ字面で照合する。
"""
import random
import struct
import unittest

from closure_scorer import layers
from closure_scorer.driver import build_opt_cache, high_optimize_fast, rand_pure_unit

import _closure_probe

THETAS = (0.05, 0.2)
OPT_N_X = 5
OPT_N_G = 4
SEED = 616
ITERS = 50
LAMBDAS = (0.0, 0.1)
# 純ベクトル乱数の単体比較の種と件数((action)モードの標本が使う乱数)。
PURE_SEEDS = (11, 424242, 987654321, 20261204)
PURE_CASES_PER_SEED = 100
# 第2タスクの作用回転((単位四元数))。
ACTION_Q = (0.5, 0.5, 0.5, 0.5)


def setUpModule():
    _closure_probe.require()


def _pack(vals) -> bytes:
    return struct.pack("<%dd" % len(vals), *[float(v) for v in vals])


def distorted_subject(seed: int = 123, scale: float = 0.1):
    """既知の同族歪み(実アフィン)を施した被験体((M1-g)予備実測と同じ作り)。"""
    from closure_probe.rungs import identity_params, make_kappa
    from closure_probe.subjects import ExactProductSubject

    rng = random.Random(seed)
    params = tuple(p + rng.gauss(0.0, scale) for p in identity_params("affine20"))
    kappa = make_kappa("affine20", params)
    base = ExactProductSubject()

    def subject(x):
        return kappa(tuple(base(x)))

    return subject


def distorted_action_subject(seed: int = 123, scale: float = 0.1):
    """第2タスクの同族歪み(実アフィン)を施した被験体((action)モードの標本用)。"""
    from closure_probe.rungs import identity_params, make_kappa
    from closure_probe.subjects import ExactActionSubject

    rng = random.Random(seed)
    params = tuple(p + rng.gauss(0.0, scale) for p in identity_params("affine20"))
    kappa = make_kappa("affine20", params)
    base = ExactActionSubject()

    def subject(x):
        return kappa(tuple(base(x)))

    return subject


class TestRandPureUnit(unittest.TestCase):
    """(rand_pure_unit)単体の(bit)一致((quat.rand_pure_unit)の写し)。"""

    def test_rand_pure_unit_bits(self):
        from closure_probe.quat import rand_pure_unit as ref

        matched = 0
        for seed in PURE_SEEDS:
            ours_rng = random.Random(seed)
            ref_rng = random.Random(seed)
            for _ in range(PURE_CASES_PER_SEED):
                ours = rand_pure_unit(ours_rng)
                expected = ref(ref_rng)
                self.assertEqual(len(ours), 4)
                self.assertEqual(_pack([ours[0]]), _pack([0.0]))
                self.assertEqual(_pack(ours), _pack(expected))
                matched += 1
        self.assertEqual(matched, len(PURE_SEEDS) * PURE_CASES_PER_SEED)


class TestDriverGolden(unittest.TestCase):
    """正本(rungs.high_optimize)との完全一致。"""

    @classmethod
    def setUpClass(cls):
        from closure_probe.rungs import build_opt_cache as ref_build

        # クラス属性に置くと束縛メソッドになるため、(staticmethod)で包む。
        cls.subject = staticmethod(distorted_subject())
        cls.cache = ref_build(cls.subject, thetas=THETAS, opt_n_x=OPT_N_X, opt_n_g=OPT_N_G, seed=SEED,
                              mode="product")

    def test_driver_bits(self):
        from closure_probe.rungs import high_optimize, identity_distance, make_kappa
        from closure_probe.rungs import _score_parts
        from closure_probe.verdict import NONTRIVIAL_RATIO_FLOOR as FLOOR

        matched = 0
        for rung in layers.RUNGS:
            for lam in LAMBDAS:
                ref = high_optimize(
                    self.subject,
                    rung=rung,
                    lam=lam,
                    iters=ITERS,
                    seed=SEED,
                    mode="product",
                    cache=self.cache,
                )
                got = high_optimize_fast(
                    self.subject,
                    rung=rung,
                    lam=lam,
                    iters=ITERS,
                    seed=SEED,
                    mode="product",
                    cache=self.cache,
                )
                self.assertEqual(got.params, ref.params, msg=f"{rung} lambda={lam} の(params)が違う")
                self.assertEqual(got.accepts, ref.accepts, msg=f"{rung} lambda={lam} の(accepts)が違う")
                self.assertEqual(_pack([got.opt_score]), _pack([ref.opt_score]))
                self.assertEqual(_pack([got.penalty]), _pack([ref.penalty]))
                self.assertEqual(_pack([got.opt_cons_max]), _pack([ref.opt_cons_max]))
                self.assertEqual(_pack([got.opt_ratio_min]), _pack([ref.opt_ratio_min]))
                # 丸め前の生値: 正本側は最終パラメータで(score)閉包を再評価して得る。
                # (_score_parts)の3値目は早期棄却の有無(ここは完全評価なので常に(False))。
                kappa = make_kappa(rung, ref.params)
                cons_max, ratio_min, _ = _score_parts(kappa, self.cache, sorted(self.cache.keys()))
                raw_score = (
                    float("inf")
                    if ratio_min < FLOOR
                    else cons_max + lam * identity_distance(rung, ref.params)
                )
                self.assertEqual(_pack([got.opt_score_raw]), _pack([raw_score]))
                self.assertEqual(_pack([got.opt_cons_max_raw]), _pack([cons_max]))
                self.assertEqual(_pack([got.opt_ratio_min_raw]), _pack([ratio_min]))
                self.assertEqual(
                    _pack([got.penalty_raw]), _pack([identity_distance(rung, ref.params)])
                )
                matched += 1
        self.assertEqual(matched, len(layers.RUNGS) * len(LAMBDAS))

    def test_build_opt_cache_bits(self):
        """キャッシュの構築((build_opt_cache)の写し)が正本と(byte)列まで一致する。"""
        from closure_probe.rungs import build_opt_cache as ref_build

        ours = build_opt_cache(self.subject, thetas=THETAS, opt_n_x=OPT_N_X, opt_n_g=OPT_N_G, seed=SEED,
                               mode="product")
        ref = ref_build(self.subject, thetas=THETAS, opt_n_x=OPT_N_X, opt_n_g=OPT_N_G, seed=SEED,
                        mode="product")
        self.assertEqual(sorted(ours.keys()), sorted(ref.keys()))
        count = 0
        for theta in ref:
            ours_groups = ours[theta]
            ref_groups = ref[theta]
            self.assertEqual(len(ours_groups), len(ref_groups))
            for ours_group, ref_group in zip(ours_groups, ref_groups):
                self.assertEqual(len(ours_group), len(ref_group))
                for (og, ox), (rg, rx) in zip(ours_group, ref_group):
                    self.assertEqual(_pack(og), _pack(rg))
                    self.assertEqual(_pack(ox), _pack(rx))
                    count += 1
        self.assertEqual(count, len(THETAS) * OPT_N_G * OPT_N_X)

    def test_build_opt_cache_bits_action(self):
        """(action)モードのキャッシュ構築が正本と(byte)列まで一致する。"""
        from closure_probe.rungs import build_opt_cache as ref_build

        subject = distorted_action_subject()
        ours = build_opt_cache(subject, thetas=THETAS, opt_n_x=OPT_N_X, opt_n_g=OPT_N_G, seed=SEED,
                               mode="action", q=ACTION_Q)
        ref = ref_build(subject, thetas=THETAS, opt_n_x=OPT_N_X, opt_n_g=OPT_N_G, seed=SEED,
                        mode="action", q=ACTION_Q)
        self.assertEqual(sorted(ours.keys()), sorted(ref.keys()))
        count = 0
        for theta in ref:
            ours_groups = ours[theta]
            ref_groups = ref[theta]
            self.assertEqual(len(ours_groups), len(ref_groups))
            for ours_group, ref_group in zip(ours_groups, ref_groups):
                self.assertEqual(len(ours_group), len(ref_group))
                for (og, ox), (rg, rx) in zip(ours_group, ref_group):
                    self.assertEqual(_pack(og), _pack(rg))
                    self.assertEqual(_pack(ox), _pack(rx))
                    count += 1
        self.assertEqual(count, len(THETAS) * OPT_N_G * OPT_N_X)

    def test_driver_without_cache(self):
        """キャッシュを渡さない経路でも正本と一致する(標本の乱数列まで同じ)。"""
        from closure_probe.rungs import high_optimize

        for rung in ("affine20", "hidden24"):
            for lam in LAMBDAS:
                ref = high_optimize(
                    self.subject,
                    rung=rung,
                    lam=lam,
                    thetas=THETAS,
                    opt_n_x=OPT_N_X,
                    opt_n_g=OPT_N_G,
                    iters=ITERS,
                    seed=SEED,
                    mode="product",
                )
                got = high_optimize_fast(
                    self.subject,
                    rung=rung,
                    lam=lam,
                    thetas=THETAS,
                    opt_n_x=OPT_N_X,
                    opt_n_g=OPT_N_G,
                    iters=ITERS,
                    seed=SEED,
                    mode="product",
                )
                self.assertEqual(got.params, ref.params)
                self.assertEqual(got.accepts, ref.accepts)
                self.assertEqual(_pack([got.opt_score]), _pack([ref.opt_score]))
                self.assertEqual(_pack([got.penalty]), _pack([ref.penalty]))

    def test_result_fields(self):
        got = high_optimize_fast(
            self.subject, rung="hidden48", lam=0.01, iters=ITERS, seed=SEED, cache=self.cache
        )
        self.assertEqual(got.rung, "hidden48")
        self.assertEqual(got.lam, 0.01)
        self.assertEqual(got.iters, ITERS)
        self.assertEqual(len(got.params), layers.n_params("hidden48"))
        self.assertEqual(got.opt_score, round(got.opt_score_raw, 6))
        self.assertEqual(got.penalty, round(got.penalty_raw, 6))


if __name__ == "__main__":
    unittest.main()

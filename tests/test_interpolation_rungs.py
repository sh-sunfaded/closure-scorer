"""M1-h補間3段の(scorer)対応。(closure_probe)を正本とする(bit)一致試験。

(linear12)・(linear14)・(affine18)は、(affine20)ベクトルの先頭を自由成分とし、残りを
(恒等)の値へ固定する部分族。宣言・恒等初期値・(kappa)だけでなく、(GaugeScorer)と
駆動まで同じ入力で照合する。
"""
import random
import struct
import unittest

import closure_scorer
from closure_scorer import layers
from closure_scorer.closure_probe_adapter import GaugeScorer

import _closure_probe

M1H_RUNGS = ("linear12", "linear14", "affine18")
THETAS = (0.05, 0.1)


def setUpModule():
    _closure_probe.require()


def _pack(vals) -> bytes:
    return struct.pack("<%dd" % len(vals), *[float(v) for v in vals])


def _unit(rng: random.Random) -> tuple:
    return closure_scorer.normalize(tuple(rng.gauss(0.0, 1.0) for _ in range(4)))


def _random_params(identity: tuple, seed: int) -> tuple:
    rng = random.Random(seed)
    return tuple(p + rng.gauss(0.0, 0.05) for p in identity)


class TestInterpolationRungs(unittest.TestCase):
    def test_declaration_and_identity_match_reference(self):
        from closure_probe.rungs import M1H_RUNGS as REFERENCE_RUNGS
        from closure_probe.rungs import PARAMS_BY_RUNG, identity_params as reference_identity

        self.assertEqual(M1H_RUNGS, REFERENCE_RUNGS)
        for rung in M1H_RUNGS:
            with self.subTest(rung=rung):
                self.assertIn(rung, layers.RUNGS)
                spec = layers.rung_spec(rung)
                self.assertEqual(spec["form"], layers.AFFINE)
                self.assertEqual(spec["layers"], ())
                self.assertEqual(layers.n_params(rung), PARAMS_BY_RUNG[rung])
                self.assertEqual(layers.identity_params(rung), reference_identity(rung))

    def test_kappa_bits_match_reference(self):
        from closure_probe.rungs import identity_params as reference_identity
        from closure_probe.rungs import make_kappa

        for rung in M1H_RUNGS:
            identity = reference_identity(rung)
            for params in (identity, _random_params(identity, 731)):
                with self.subTest(rung=rung, n_params=len(params)):
                    spec = layers.rung_spec(rung)
                    reference = make_kappa(rung, params)
                    rng = random.Random(f"{rung}:{len(params)}")
                    for _ in range(32):
                        u = _unit(rng)
                        self.assertEqual(
                            _pack(layers.kappa_eval(spec, params, u)),
                            _pack(reference(u)),
                            msg=f"{rung} の(kappa)が正本と一致しない",
                        )

    def test_wrong_param_count_raises(self):
        from closure_probe.rungs import PARAMS_BY_RUNG

        for rung in M1H_RUNGS:
            with self.subTest(rung=rung):
                spec = layers.rung_spec(rung)
                with self.assertRaises(ValueError):
                    layers.kappa_eval(spec, (0.0,) * (PARAMS_BY_RUNG[rung] + 1), (1.0, 0.0, 0.0, 0.0))

    def test_scorer_and_driver_match_reference(self):
        from closure_probe.rungs import build_opt_cache, high_optimize, score_params
        from closure_probe.rungs import identity_params as reference_identity
        from closure_probe.subjects import ExactProductSubject

        subject = ExactProductSubject()
        cache = build_opt_cache(subject, thetas=THETAS, opt_n_x=3, opt_n_g=3, seed=7, mode="product")
        for rung in M1H_RUNGS:
            with self.subTest(rung=rung):
                identity = reference_identity(rung)
                params = _random_params(identity, 991)
                expected_score = score_params(rung, params, cache, THETAS, 0.01)
                scorer = GaugeScorer(rung=rung, lam=0.01, thetas=THETAS, cache=cache)
                self.assertEqual(_pack(scorer.score(params)), _pack(expected_score[:3]))

                expected = high_optimize(
                    subject,
                    rung=rung,
                    lam=0.01,
                    thetas=THETAS,
                    iters=5,
                    seed=7,
                    cache=cache,
                )
                got = closure_scorer.high_optimize_fast(
                    subject,
                    rung=rung,
                    lam=0.01,
                    thetas=THETAS,
                    iters=5,
                    seed=7,
                    cache=cache,
                )
                self.assertEqual(got.params, expected.params)
                self.assertEqual(got.accepts, expected.accepts)
                self.assertEqual(got.opt_score, expected.opt_score)
                self.assertEqual(got.opt_cons_max, expected.opt_cons_max)
                self.assertEqual(got.opt_ratio_min, expected.opt_ratio_min)
                self.assertEqual(got.penalty, expected.penalty)


if __name__ == "__main__":
    unittest.main()

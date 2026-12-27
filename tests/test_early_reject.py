"""(T5) 早期棄却(案(A))の証明テスト。(SPEC)第6節(T5)。2026-12-04の決定12で
(score)は常に完全な3値、(decide)が早期棄却の入口、という分離に変わった。

(decide)の受理判定が(score)からの判定と200提案で完全一致することを検査する(決定不変の直接実証)。
打ち切りが実際に起きた回数を観測点として数え、打ち切った提案は(best)を下回らないこと、
受理される提案は(score)と同じ完全な3値になることを直接確かめる。(score)自体は打ち切らない。
"""
import random
import struct
import unittest

from closure_scorer import layers
from closure_scorer.closure_probe_adapter import GaugeScorer

import _closure_probe

THETAS = (0.05, 0.1, 0.2, 0.4)
OPT_N_X = 5
OPT_N_G = 4
CACHE_SEED = 4242
PROPOSALS = 200
LAMBDAS = (0.0, 0.1)
STEPS = (0.02, 0.15, 0.6)


def setUpModule():
    _closure_probe.require()


def _pack3(vals) -> bytes:
    return struct.pack("<3d", *[float(v) for v in vals])


def _pack1(val) -> bytes:
    return struct.pack("<d", float(val))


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


def reduced_cache():
    from closure_probe.rungs import build_opt_cache

    return build_opt_cache(
        distorted_subject(), thetas=THETAS, opt_n_x=OPT_N_X, opt_n_g=OPT_N_G, seed=CACHE_SEED, mode="product"
    )


def candidates(rung: str):
    """高いスコアの提案(歩幅0.6)を含む乱数提案列。"""
    rng = random.Random(f"early-reject:{rung}")
    pid = layers.identity_params(rung)
    out = []
    for i in range(PROPOSALS):
        step = STEPS[i % len(STEPS)]
        out.append(tuple(p + rng.gauss(0.0, step) for p in pid))
    return out


class TestEarlyReject(unittest.TestCase):
    """早期棄却を入れても受理判定と受理時の値が変わらないこと。"""

    @classmethod
    def setUpClass(cls):
        cls.cache = reduced_cache()

    def test_decide_matches_score(self):
        total_aborts = 0
        identical_calls = 0
        high_score_calls = 0
        accepted_total = 0
        for rung in layers.RUNGS:
            props = candidates(rung)
            for lam in LAMBDAS:
                full = GaugeScorer(rung=rung, lam=lam, thetas=THETAS, cache=self.cache)
                fast = GaugeScorer(rung=rung, lam=lam, thetas=THETAS, cache=self.cache)
                pid = layers.identity_params(rung)
                best = full.score(pid)[0]
                for cand in props:
                    s_full, c_full, r_full = full.score(cand)
                    before = fast.aborts()
                    s_dec, c_dec, r_dec = fast.decide(cand, best)
                    aborted = fast.aborts() > before
                    if aborted:
                        total_aborts += 1
                    accept_full = s_full < best
                    accept_dec = s_dec < best
                    self.assertEqual(accept_full, accept_dec, msg=f"{rung} lambda={lam} で受理判定が変わった")
                    if aborted:
                        # 打ち切った提案は(best)を下回らない(受理されない)。
                        self.assertGreaterEqual(s_dec, best)
                    else:
                        self.assertEqual(_pack3((s_full, c_full, r_full)), _pack3((s_dec, c_dec, r_dec)))
                        identical_calls += 1
                    if accept_full:
                        # 受理される提案は必ず完全な3値になる。
                        self.assertEqual(_pack3((s_full, c_full, r_full)), _pack3((s_dec, c_dec, r_dec)))
                        best = s_full
                        accepted_total += 1
                    if s_full - best > 0.05:
                        high_score_calls += 1
        self.assertGreater(total_aborts, 0, msg="打ち切りが1件も起きていない(検査が効いていない)")
        self.assertGreater(high_score_calls, 0, msg="高いスコアの提案が検査に含まれていない")
        self.assertGreater(identical_calls, 0, msg="打ち切りの無い呼び出しが検査に含まれていない")
        self.assertEqual(accepted_total, identical_calls, msg="採られる提案が打ち切りの無い呼び出しと一致しない")
        self.assertEqual(full.aborts(), 0, msg="(score)が打ち切っている")

    def test_score_never_aborts(self):
        """(score)は常に完全な3値(打ち切りをしない)。黄金検収の照合対象の契約。"""
        scorer = GaugeScorer(rung="hidden48", lam=0.1, thetas=THETAS, cache=self.cache)
        pid = layers.identity_params("hidden48")
        best = scorer.score(pid)[0]
        for cand in candidates("hidden48")[:50]:
            scorer.score(cand)
        self.assertEqual(scorer.aborts(), 0)
        self.assertTrue(best >= 0.0)

    def test_aborts_are_observable(self):
        scorer = GaugeScorer(rung="hidden24", lam=0.0, thetas=THETAS, cache=self.cache)
        pid = layers.identity_params("hidden24")
        best = scorer.score(pid)[0]
        base = scorer.aborts()
        for cand in candidates("hidden24")[:20]:
            scorer.decide(cand, best)
        self.assertGreaterEqual(scorer.aborts(), base)

    def test_zero_norm_proposal_raises(self):
        scorer = GaugeScorer(rung="hidden24", lam=0.0, thetas=THETAS, cache=self.cache)
        with self.assertRaises(ValueError):
            scorer.score((0.0,) * 24)
        with self.assertRaises(ValueError):
            scorer.decide((0.0,) * 24, 1.0)


if __name__ == "__main__":
    unittest.main()

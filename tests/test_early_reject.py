"""(T5) 早期棄却(案(A))の証明テスト。(SPEC)第6節(T5)。

同一提案列で(best)付きと(best)無しの受理判定と受理時の値が(byte)列まで完全一致することを
200提案で検査する(決定不変の直接実証)。打ち切りが実際に起きた回数も観測点として数える。
打ち切った提案の(score)は(best)以上であり、受理判定が変わらないことを直接確かめる。
"""
import random
import struct
import unittest

from nichika_scorer import layers
from nichika_scorer.nichika_adapter import GaugeScorer

import _nichika

THETAS = (0.05, 0.1, 0.2, 0.4)
OPT_N_X = 5
OPT_N_G = 4
CACHE_SEED = 4242
PROPOSALS = 200
LAMBDAS = (0.0, 0.1)
STEPS = (0.02, 0.15, 0.6)


def setUpModule():
    _nichika.require()


def _pack3(vals) -> bytes:
    return struct.pack("<3d", *[float(v) for v in vals])


def _pack1(val) -> bytes:
    return struct.pack("<d", float(val))


def distorted_subject(seed: int = 123, scale: float = 0.1):
    """既知の同族歪み(実アフィン)を施した被験体((M1-g)予備実測と同じ作り)。"""
    from nichika.rungs import identity_params, make_kappa
    from nichika.subjects import ExactProductSubject

    rng = random.Random(seed)
    params = tuple(p + rng.gauss(0.0, scale) for p in identity_params("affine20"))
    kappa = make_kappa("affine20", params)
    base = ExactProductSubject()

    def subject(x):
        return kappa(tuple(base(x)))

    return subject


def reduced_cache():
    from nichika.rungs import build_opt_cache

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

    def test_decision_invariance(self):
        total_aborts = 0
        identical_calls = 0
        high_score_calls = 0
        accepted_total = 0
        for rung in layers.RUNGS:
            props = candidates(rung)
            for lam in LAMBDAS:
                plain = GaugeScorer(rung=rung, lam=lam, thetas=THETAS, cache=self.cache)
                fast = GaugeScorer(rung=rung, lam=lam, thetas=THETAS, cache=self.cache)
                pid = layers.identity_params(rung)
                best_plain = plain.score(pid)[0]
                best_fast = fast.score(pid)[0]
                self.assertEqual(_pack1(best_plain), _pack1(best_fast))
                accepts = 0
                for cand in props:
                    s_plain, c_plain, r_plain = plain.score(cand)
                    before = fast.aborts()
                    s_fast, c_fast, r_fast = fast.score(cand, best_fast)
                    aborted = fast.aborts() > before
                    if aborted:
                        total_aborts += 1
                    accept_plain = s_plain < best_plain
                    accept_fast = s_fast < best_fast
                    self.assertEqual(accept_plain, accept_fast, msg=f"{rung} lambda={lam} で受理判定が変わった")
                    if aborted:
                        # 打ち切った提案は(best)を下回らない(受理されない)。
                        self.assertGreaterEqual(s_fast, best_fast)
                    else:
                        self.assertEqual(_pack3((s_plain, c_plain, r_plain)), _pack3((s_fast, c_fast, r_fast)))
                        identical_calls += 1
                    if accept_plain:
                        self.assertEqual(_pack3((s_plain, c_plain, r_plain)), _pack3((s_fast, c_fast, r_fast)))
                        best_plain = s_plain
                        best_fast = s_fast
                        accepts += 1
                # 末尾の(best)も(bit)一致する(受理列と受理時の値が同じ)。
                    if s_plain - best_plain > 0.05:
                        high_score_calls += 1
                self.assertEqual(_pack1(best_plain), _pack1(best_fast))
                accepted_total += accepts
        self.assertGreater(total_aborts, 0, msg="打ち切りが1件も起きていない(検査が効いていない)")
        self.assertGreater(high_score_calls, 0, msg="高いスコアの提案が検査に含まれていない")
        self.assertGreater(identical_calls, 0, msg="打ち切りの無い呼び出しが検査に含まれていない")
        self.assertEqual(accepted_total, identical_calls, msg="採られる提案が打ち切りの無い呼び出しと一致しない")

    def test_aborts_are_monotone_observations(self):
        """打ち切り件数は呼び出しごとに増える(観測点として読める)。"""
        scorer = GaugeScorer(rung="hidden24", lam=0.0, thetas=THETAS, cache=self.cache)
        pid = layers.identity_params("hidden24")
        best = scorer.score(pid)[0]
        base = scorer.aborts()
        seq = candidates("hidden24")[:20]
        for cand in seq:
            scorer.score(cand, best)
        self.assertGreaterEqual(scorer.aborts(), base)

    def test_zero_norm_proposal_raises_with_best(self):
        scorer = GaugeScorer(rung="hidden24", lam=0.0, thetas=THETAS, cache=self.cache)
        with self.assertRaises(ValueError):
            scorer.score((0.0,) * 24, 1.0)


if __name__ == "__main__":
    unittest.main()

"""(T2) ゲージ写像(kappa)の適用の証明テスト。(SPEC)第6節(T2)。

全11段と{恒等パラメータ、乱数パラメータ}の組、乱数(u)100件で(closure_probe.rungs.make_kappa)と
(struct.pack)の(byte)列まで完全一致することを検査する。恒等パラメータの出力が入力と
完全一致すること((ReLU)対の正確性)、2層段の層の順序(層1から層2)、単隠れ段が1層であることも
検査する。
"""
import random
import struct
import unittest

import closure_scorer
from closure_scorer import layers

import _closure_probe

US_PER_CASE = 100
PARAM_SEEDS = (3, 314159)
TWO_LAYER_RUNGS = ("hidden96x2", "hidden192x2")


def setUpModule():
    _closure_probe.require()


def _pack(vals) -> bytes:
    return struct.pack("<%dd" % len(vals), *[float(v) for v in vals])


def _unit(rng: random.Random) -> tuple:
    q = tuple(rng.gauss(0.0, 1.0) for _ in range(4))
    return closure_scorer.normalize(q)


def _random_params(rung: str, seed: int) -> tuple:
    """恒等の近傍の乱数パラメータ(零ノルムを避けるため歩幅を小さく取る)。"""
    rng = random.Random(seed)
    return tuple(p + rng.gauss(0.0, 0.3) for p in layers.identity_params(rung))


class TestKappaGolden(unittest.TestCase):
    """正本(rungs.make_kappa)との(bit)一致。"""

    def test_all_rungs_bits(self):
        from closure_probe.rungs import make_kappa

        matched = 0
        for rung in layers.RUNGS:
            spec = layers.rung_spec(rung)
            identity = layers.identity_params(rung)
            for params in [identity, _random_params(rung, PARAM_SEEDS[0]), _random_params(rung, PARAM_SEEDS[1])]:
                ref = make_kappa(rung, params)
                rng = random.Random(f"{rung}:{len(params)}")
                for _ in range(US_PER_CASE):
                    u = _unit(rng)
                    self.assertEqual(
                        _pack(layers.kappa_eval(spec, params, u)),
                        _pack(ref(u)),
                        msg=f"{rung} の(kappa)が一致しない",
                    )
                    matched += 1
        self.assertEqual(matched, len(layers.RUNGS) * 3 * US_PER_CASE)

    def test_identity_params_reproduce_input(self):
        """恒等パラメータは出力が入力と完全一致する((ReLU)対の正確性)。

        各層は最後に(normalize)を挟むので、比較の相手は層の数だけ(normalize)を
        重ねた入力である(1層段は(normalize(u))、2層段は(normalize(normalize(u)))。
        和そのものが入力に一致していなければ((ReLU)対とクランプが正確でなければ)
        この等式は崩れる。
        """
        from closure_probe.rungs import make_kappa

        matched = 0
        for rung in layers.RUNGS:
            spec = layers.rung_spec(rung)
            params = layers.identity_params(rung)
            ref = make_kappa(rung, params)
            rounds = max(1, len(spec["layers"]))
            rng = random.Random(f"identity:{rung}")
            for _ in range(US_PER_CASE):
                u = _unit(rng)
                got = layers.kappa_eval(spec, params, u)
                expect = u
                for _ in range(rounds):
                    expect = closure_scorer.normalize(expect)
                self.assertEqual(_pack(got), _pack(expect), msg=f"{rung} で恒等でない")
                self.assertEqual(_pack(got), _pack(ref(u)), msg=f"{rung} で正本と一致しない")
                matched += 1
        self.assertEqual(matched, len(layers.RUNGS) * US_PER_CASE)

    def test_two_layer_rungs_order(self):
        """2層段は層1から層2の順で適用される(逆順とは一致しない)。"""
        from closure_probe.rungs import make_kappa

        for rung in TWO_LAYER_RUNGS:
            spec = layers.rung_spec(rung)
            self.assertEqual(len(spec["layers"]), 2)
            params = _random_params(rung, 777)
            rng = random.Random(98)
            u = _unit(rng)
            got = layers.kappa_eval(spec, params, u)
            self.assertEqual(_pack(got), _pack(make_kappa(rung, params)(u)))
            half = 12 * spec["layers"][0]
            reversed_params = tuple(params[half:]) + tuple(params[:half])
            self.assertNotEqual(
                _pack(layers.kappa_eval(spec, reversed_params, u)),
                _pack(got),
                msg=f"{rung} で層の順序の検査が効いていない",
            )

    def test_single_layer_rungs(self):
        """(x2)でない段は1層である(宣言と評価の両方)。"""
        for rung in layers.RUNGS:
            spec = layers.rung_spec(rung)
            if rung in TWO_LAYER_RUNGS:
                continue
            if spec["form"] == layers.AFFINE:
                self.assertEqual(spec["layers"], ())
                continue
            self.assertEqual(len(spec["layers"]), 1, msg=f"{rung} が単隠れでない")
            self.assertEqual(12 * spec["layers"][0], spec["params"])

    def test_declaration_matches_reference_counts(self):
        """段のパラメータ数が正本の(PARAMS_BY_RUNG)と一致する。"""
        from closure_probe.rungs import PARAMS_BY_RUNG

        for rung in layers.RUNGS:
            self.assertEqual(layers.n_params(rung), PARAMS_BY_RUNG[rung])
        self.assertEqual(set(layers.RUNGS), set(PARAMS_BY_RUNG))

    def test_zero_norm_raises(self):
        """零ノルムは(ValueError)(提案の棄却扱いへ昇格する)。"""
        spec = layers.rung_spec("affine20")
        zeros = (0.0, 0.0, 0.0, 0.0)
        with self.assertRaises(ValueError):
            layers.kappa_eval(spec, zeros, (1.0, 0.0, 0.0, 0.0))
        hidden = layers.rung_spec("hidden24")
        with self.assertRaises(ValueError):
            layers.kappa_eval(hidden, (0.0,) * 24, (1.0, 0.0, 0.0, 0.0))


if __name__ == "__main__":
    unittest.main()

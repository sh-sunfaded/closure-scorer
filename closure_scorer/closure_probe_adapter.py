"""(L2) (closure_probe)アダプタ。キャッシュの(dict)形式・(score)閉包の意味論・プロトコル定数のピン留め。

汎用化しない層である((SPEC)第2節)。プロトコル定数をデータ渡しにすると間違って変えられるので、
ここでピン留めし、(_core)側の凍結定数と一致することをテストで突き合わせる。
"""
from array import array

from . import _core
from .layers import identity_params, rung_spec

# プロトコル定数のピン留め。(closure_probe)の(measure.py)(verdict.py)(capacity.py)(rungs.py)と同じ値。
EPS = 1e-9
DEFAULT_THETAS = (0.05, 0.1, 0.2, 0.4)
NONTRIVIAL_RATIO_FLOOR = 0.05
SIGMA_FLOOR = 0.01
SIGMA_HALFLIFE = 100.0
IDENTITY_QUAT = (1.0, 0.0, 0.0, 0.0)


def flatten_cache(cache, thetas):
    """(dict)のキャッシュを平坦な倍精度列に展開する((numpy)非依存)。

    戻り値は(平坦な(array)、掃引角ごとの群数、1群あたりの対数)。
    並びは掃引角の順、群の順、対の順。1提案あたりの変換ではなく(1回)の変換で足りる。
    """
    flat = array("d")
    n_gammas = []
    n_pairs = None
    for theta in thetas:
        if theta not in cache:
            raise ValueError(f"キャッシュに無い掃引角: {theta}")
        groups = cache[theta]
        n_gammas.append(len(groups))
        for group in groups:
            if n_pairs is None:
                n_pairs = len(group)
            elif len(group) != n_pairs:
                raise ValueError("キャッシュの対数が群ごとに揃っていない")
            for out_g, out_x in group:
                flat.extend(out_g)
                flat.extend(out_x)
    if n_pairs is None:
        raise ValueError("キャッシュが空")
    return flat, tuple(n_gammas), n_pairs


class GaugeScorer:
    """(SPEC)第2節のスコア評価器。キャッシュを(C++)側メモリに保持して反復呼び出す。"""

    def __init__(self, *, rung: str, lam: float = 0.0, thetas=None, cache: dict):
        spec = rung_spec(rung)
        self.rung = rung
        self.lam = float(lam)
        self.spec = spec
        if thetas is None:
            keys = [float(t) for t in sorted(cache.keys())]
        else:
            keys = [float(t) for t in thetas]
            for theta in keys:
                if theta not in cache:
                    raise ValueError(f"キャッシュに無い掃引角: {theta}")
        self.thetas = tuple(keys)
        flat, n_gammas, n_pairs = flatten_cache(cache, self.thetas)
        self.n_gammas = n_gammas
        self.n_pairs = n_pairs
        self.n_values = len(flat)
        self._core = _core.Scorer(
            form=spec["form"],
            layers=tuple(spec["layers"]),
            lam=self.lam,
            thetas=self.thetas,
            n_gammas=n_gammas,
            n_pairs=n_pairs,
            pairs=flat.tobytes(),
            identity=identity_params(rung),
        )

    def score(self, params):
        """(score, cons_max, ratio_min)を返す。常に完全な3値(早期棄却をしない)。

        意味論は(rungs.high_optimize)の(score)閉包と同じ。(ratio_min < 0.05)なら(score)は(inf)、
        それ以外は(cons_max + lam*penalty)。ゼロノルムで(normalize)が失敗する提案は
        (ValueError)を送出する(棄却扱い)。黄金検収の照合対象はこの入口。
        """
        return self._core.score(tuple(params))

    def decide(self, params, best):
        """受理判定のための入口。(best)を下回る見込みが立った時点で打ち切る((SPEC)第4節)。

        受理されない提案では暫定値を返す((score)は(best)以上)。受理される提案は必ず
        全掃引角を回すので、(score)と同じ完全な3値になる。判定は(score)からの判定と変わらない。
        """
        return self._core.decide(tuple(params), float(best))

    def aborts(self) -> int:
        """早期棄却が起きた回数(検査の観察点。意味論には関与しない)。"""
        return self._core.aborts()

"""(L2) 駆動(high_optimize_fast)。提案ループ・乱数・結果の組立は(python)のまま。

(rungs.high_optimize)と同じ引数と戻りを持つ。数値の集中箇所((kappa)適用とスコア集計)だけを
(C++)へ委ね、乱数と制御は(python)に残す((SPEC)第2節)。キャッシュの構築も(python)である
((build_opt_cache)の意味論は(nichika/rungs.py)の写し)。
"""
import math
import random
from dataclasses import dataclass

from . import _core
from .layers import identity_params
from .nichika_adapter import DEFAULT_THETAS, IDENTITY_QUAT, SIGMA_FLOOR, SIGMA_HALFLIFE, GaugeScorer

# 零軸の閾値((quat.perturb)の字面)と、次元の数。
AXIS_FLOOR = 1e-12


@dataclass(frozen=True)
class HighOptResult:
    """1つの(段, λ)の焼きなまし結果((rungs.HighOpt)と同じ欄+丸め前の生値)。"""

    rung: str
    lam: float
    params: tuple
    iters: int
    accepts: int
    opt_score: float
    opt_cons_max: float
    opt_ratio_min: float
    penalty: float
    opt_score_raw: float
    opt_cons_max_raw: float
    opt_ratio_min_raw: float
    penalty_raw: float


def rand_unit_q(rng: random.Random) -> tuple:
    """等方的な単位四元数((quat.rand_unit_q)の写し)。"""
    return _core.normalize(tuple(rng.gauss(0.0, 1.0) for _ in range(4)))


def rand_pure_unit(rng: random.Random) -> tuple:
    """等方的な純ベクトルの単位四元数((quat.rand_pure_unit)の写し)。"""
    x = rng.gauss(0.0, 1.0)
    y = rng.gauss(0.0, 1.0)
    z = rng.gauss(0.0, 1.0)
    n = math.sqrt(_core.sum_floats([x * x, y * y, z * z]))
    return (0.0, x / n, y / n, z / n)


def perturb(rng: random.Random, theta: float) -> tuple:
    """回転角(theta)の攪動四元数((quat.perturb)の写し)。"""
    axis = rand_unit_q(rng)[1:]
    n = math.sqrt(_core.sum_floats([c * c for c in axis]))
    if n < AXIS_FLOOR:
        return IDENTITY_QUAT
    h = theta / 2.0
    return (math.cos(h), axis[0] * math.sin(h) / n, axis[1] * math.sin(h) / n, axis[2] * math.sin(h) / n)


def act(g, x) -> list:
    """第1タスクの注入((measure.act)の写し)。攪動(g)を入力(x)の第1四元数へ左掛けする。"""
    return list(_core.qmul(g, tuple(x[:4]))) + list(x[4:])


def act_vector(g, x) -> list:
    """第2タスクの注入((measure.act_vector)の写し)。攪動をベクトル引数へ左掛けする。"""
    return list(x[:4]) + list(_core.qmul(g, tuple(x[4:])))


def _sample_xs(rng: random.Random, n_x: int, mode: str, q) -> list:
    if mode == "product":
        return [list(rand_unit_q(rng)) + list(rand_unit_q(rng)) for _ in range(n_x)]
    if mode == "action":
        if q is None:
            raise ValueError("(action)モードでは固定する作用回転(q)が必須")
        return [list(q) + list(rand_pure_unit(rng)) for _ in range(n_x)]
    raise ValueError(f"未知のモード: {mode}")


def build_opt_cache(f, *, thetas=DEFAULT_THETAS, opt_n_x: int = 40, opt_n_g: int = 30, seed: int = 0,
                    mode: str = "product", q=None) -> dict:
    """最適化標本の被験体出力を先回りで計算して保存する((rungs.build_opt_cache)の写し)。

    戻り値は(掃引角)から「攪動ごとの(掛けた入力の出力, 元の入力の出力)の並び」への写像。
    """
    rng = random.Random(seed)
    act_fn = act if mode == "product" else act_vector
    xs = _sample_xs(rng, opt_n_x, mode, q)
    cache = {}
    for t in thetas:
        gammas = [perturb(rng, t) for _ in range(opt_n_g)]
        cache[float(t)] = [[(tuple(f(act_fn(g, x))), tuple(f(x))) for x in xs] for g in gammas]
    return cache


def high_optimize_fast(f, *, rung: str, lam: float = 0.0, thetas=DEFAULT_THETAS, opt_n_x: int = 40,
                       opt_n_g: int = 30, iters: int = 400, sigma: float = 0.15, seed: int = 0,
                       mode: str = "product", q=None, cache=None) -> HighOptResult:
    """1つの(段, λ)の焼きなまし((rungs.high_optimize)と同じ意味論)。

    提案乱数は(seed+1)、標本は(seed)。歩幅は(sigma)から(max(下限, sigma*0.5^(i/半減期)))へ縮む。
    スコアは(C++)の(GaugeScorer)が返し、受理判定は(python)で行う(早期棄却は(C++)側の内部)。
    """
    if cache is None:
        cache = build_opt_cache(
            f, thetas=thetas, opt_n_x=opt_n_x, opt_n_g=opt_n_g, seed=seed, mode=mode, q=q
        )
        keys = [float(t) for t in thetas]
    else:
        keys = [float(t) for t in sorted(cache.keys())]
    rng = random.Random(seed + 1)
    pid = identity_params(rung)
    scorer = GaugeScorer(rung=rung, lam=lam, thetas=keys, cache=cache)
    params = pid
    best, best_cons, best_ratio = scorer.score(params)
    accepts = 0
    for i in range(iters):
        step = max(SIGMA_FLOOR, sigma * (0.5 ** (i / SIGMA_HALFLIFE)))
        cand = tuple(c + rng.gauss(0.0, step) for c in params)
        try:
            s, cons, ratio = scorer.decide(cand, best)
        except ValueError:
            continue
        if s < best:
            params, best, best_cons, best_ratio = cand, s, cons, ratio
            accepts += 1
    penalty_raw = _core.identity_distance(params, pid)
    return HighOptResult(
        rung=rung,
        lam=float(lam),
        params=params,
        iters=iters,
        accepts=accepts,
        opt_score=round(best, 6),
        opt_cons_max=round(best_cons, 6),
        opt_ratio_min=round(best_ratio, 6),
        penalty=round(penalty_raw, 6),
        opt_score_raw=best,
        opt_cons_max_raw=best_cons,
        opt_ratio_min_raw=best_ratio,
        penalty_raw=penalty_raw,
    )

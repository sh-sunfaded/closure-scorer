"""(closure-scorer)の公開面。(SPEC)第2節・第5節。

(L0)代数コアと(L1)ゲージ評価エンジンの素の関数、(L2)の(GaugeScorer)と
駆動((high_optimize_fast))をここに出す。(numpy)は依存にしない。
"""
from ._core import (
    calib_denom,
    consistency_of,
    identity_distance,
    median,
    nontriv_ratio,
    normalize,
    qconj,
    qdist,
    qinv,
    qmean,
    qmul,
    qnorm,
    sum_floats,
)
from .layers import RUNGS, identity_params, kappa_eval, n_params, rung_spec
from .driver import HighOptResult, build_opt_cache, high_optimize_fast
from .closure_probe_adapter import DEFAULT_THETAS, EPS, NONTRIVIAL_RATIO_FLOOR, GaugeScorer

__all__ = [
    "DEFAULT_THETAS",
    "HighOptResult",
    "EPS",
    "GaugeScorer",
    "NONTRIVIAL_RATIO_FLOOR",
    "RUNGS",
    "build_opt_cache",
    "calib_denom",
    "consistency_of",
    "identity_distance",
    "high_optimize_fast",
    "median",
    "nontriv_ratio",
    "identity_params",
    "kappa_eval",
    "n_params",
    "normalize",
    "qconj",
    "qdist",
    "qinv",
    "qmean",
    "qmul",
    "qnorm",
    "rung_spec",
    "sum_floats",
]

__version__ = "0.1.0"

"""(nichika-scorer)の公開面。(SPEC)第2節・第5節。

(L0)代数コアの素の関数をここに出す。上位の層((L1)ゲージ評価・(L2)アダプタ)は
タスク(T2)以降で追加する。(numpy)は依存にしない。
"""
from ._core import normalize, qconj, qdist, qinv, qmean, qmul, qnorm, sum_floats

__all__ = [
    "normalize",
    "qconj",
    "qdist",
    "qinv",
    "qmean",
    "qmul",
    "qnorm",
    "sum_floats",
]

__version__ = "0.1.0"

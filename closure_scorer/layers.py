"""(L1) ゲージ評価エンジンの層の宣言データ。(SPEC)第2節・第6節(T2)。

段名はデータに降格し、(closure_probe)の11段は宣言の初期値セットの1つとして持つ。
データで差し替えられるのは構成(様式と層幅)だけで、演算の順序や畳み込みの向きは
正本どおり固定((_core)側)。(L0)と同様、この層は(closure_probe)への言及を持たない。
"""
from . import _core

# 様式: (affine)=実アフィン写像((A)・(u) + (b)、12/14/18/20パラメータ)、(hidden)=単隠れ四元数層。
# (hidden)の隠れ(unit)は(w, c, v)の(3x4)成分=12個、層幅(h)で(12h)個。
AFFINE = "affine"
HIDDEN = "hidden"
UNIT_PARAMS = 12
AFFINE_PARAMS = 20

# (closure_probe/rungs.py)の11段の初期値セット(総パラメータ数は正本の(PARAMS_BY_RUNG)と同じ)。
# 補間3段は(affine20)ベクトルの先頭だけを自由成分とし、残りを恒等の値へ固定する。
RUNG_SPECS = {
    "linear12": {"form": AFFINE, "layers": (), "params": 12},
    "linear14": {"form": AFFINE, "layers": (), "params": 14},
    "affine18": {"form": AFFINE, "layers": (), "params": 18},
    "affine20": {"form": AFFINE, "layers": (), "params": 20},
    "hidden24": {"form": HIDDEN, "layers": (2,), "params": 24},
    "hidden48": {"form": HIDDEN, "layers": (4,), "params": 48},
    "hidden96": {"form": HIDDEN, "layers": (8,), "params": 96},
    "hidden192": {"form": HIDDEN, "layers": (16,), "params": 192},
    "hidden384": {"form": HIDDEN, "layers": (32,), "params": 384},
    "hidden96x2": {"form": HIDDEN, "layers": (4, 4), "params": 96},
    "hidden192x2": {"form": HIDDEN, "layers": (8, 8), "params": 192},
}

RUNGS = tuple(RUNG_SPECS)

IDENTITY = (1.0, 0.0, 0.0, 0.0)
NEG_IDENTITY = (-1.0, 0.0, 0.0, 0.0)
ZERO4 = (0.0, 0.0, 0.0, 0.0)


def rung_spec(rung: str) -> dict:
    """段名から宣言を返す。"""
    try:
        return RUNG_SPECS[rung]
    except KeyError:
        raise ValueError(f"未知の段: {rung}") from None


def n_params(rung: str) -> int:
    """段のパラメータ数。"""
    return rung_spec(rung)["params"]


def identity_params(rung: str) -> tuple:
    """恒等ゲージの初期パラメータ((rungs.identity_params)と同じ並び)。

    2層段は各層が(ReLU)対で正確に恒等になる。単隠れ段の(ReLU)対は
    (unit0)=(w=E, c=0, v=E)と(unit1)=(w=-E, c=0, v=-E)で、(ReLU(z)-ReLU(-z)=z)により
    和が入力に一致する。残りの(unit)は零。
    """
    spec = rung_spec(rung)
    if spec["form"] == AFFINE:
        rows = []
        for i in range(4):
            for j in range(4):
                rows.append(1.0 if i == j else 0.0)
        full = tuple(rows) + ZERO4
        return full[: spec["params"]]
    out = []
    for h in spec["layers"]:
        out.extend(IDENTITY + ZERO4 + IDENTITY)
        out.extend(NEG_IDENTITY + ZERO4 + NEG_IDENTITY)
        out.extend((0.0,) * (UNIT_PARAMS * (h - 2)))
    return tuple(out)


def kappa_eval(spec: dict, params, u):
    """宣言(spec)とパラメータ(params)でゲージ写像(u -> 単位四元数)を評価する。

    (spec)は{"form": 様式, "layers": 層幅の並び}。(bit)同一のため演算の順序は固定。
    零ノルムは(ValueError)を送出する(提案は棄却扱い)。
    """
    return _core.kappa_eval(spec["form"], tuple(spec["layers"]), tuple(params), tuple(u))


def kappa_of(rung: str):
    """段名から評価器(パラメータ -> 単位四元数 -> 単位四元数)を作る。"""
    spec = rung_spec(rung)

    def kappa(params):
        return lambda u: kappa_eval(spec, params, u)

    return kappa

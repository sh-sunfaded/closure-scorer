"""本丸黄金: (M1-g)予備実測プロトコルの再現比較(ハーネスを使用)。(SPEC)第6節(T7)。

同族歪み(実アフィン・乱数種123・倍率0.1)の被験体を作り、予備実測と同じ標本
(掃引角4・標本40掛ける30・乱数種9800)のキャッシュで、漸近段4段を反復800で最適化する。
高速側の観察値を、正本(python)と黄金値((SPEC)第6節(T7)に埋めた値)の両方に突き合わせる。

使い方(リポジトリ根から):
    python3 scripts/golden_preflight.py                  # 高速側のみ(約3秒)・黄金値と照合
    python3 scripts/golden_preflight.py --reference      # 正本側も回して値ごとに差分比較(長時間)
    python3 scripts/golden_preflight.py --iters 50 --lambdas 0 0.1 --json /tmp/preflight.json

(正本側は1段1(λ)あたり数分かかる。通常の(push)は(CI)の縮小プロトコルに限り、フルは
(workflow_dispatch)の手動実行にする((SPEC)第5節)。
"""
import argparse
import json
import os
import random
import sys

# 導入済みパッケージを覆い隠さないため、本(repo)の根は末尾に足す(決定19)。
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
_CLOSURE_PROBE = os.environ.get("CLOSURE_PROBE_PATH") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "closure-probe"
)
if os.path.isdir(os.path.join(_CLOSURE_PROBE, "closure_probe")):
    sys.path.insert(0, os.path.abspath(_CLOSURE_PROBE))

from closure_scorer.harness import GoldenHarness, summary, to_json  # noqa: E402
from closure_scorer.closure_probe_adapter import DEFAULT_THETAS  # noqa: E402

# 予備実測プロトコル((scripts/m1g_preflight.py)と同じ作り)。
SUBJECT_SEED = 123
SUBJECT_SCALE = 0.1
CACHE_SEED = 9800
OPT_N_X = 40
OPT_N_G = 30
ITERS = 800
LAMBDAS = (0.0, 0.01, 0.1)
GOLDEN_RUNGS = ("hidden192", "hidden384", "hidden96x2", "hidden192x2")

# 黄金値((SPEC)第6節(T7)。正本側で2026-12-04に2回の実測で同一値を確認済み)。
GOLDEN_IDENTITY_CONS_MAX = 0.125046
GOLDEN = {
    "hidden192": {"opt_cons_max": 0.06775, "accepts": 23},
    "hidden384": {"opt_cons_max": 0.066451, "accepts": 24},
    "hidden96x2": {"opt_cons_max": 0.083079, "accepts": 9},
    "hidden192x2": {"opt_cons_max": 0.086685, "accepts": 12},
}
# (λ)=1.0は受理0・罰項0(恒等から動かない)。
GOLDEN_LAM1 = {"accepts": 0, "penalty": 0.0}


def distorted_subject(seed: int = SUBJECT_SEED, scale: float = SUBJECT_SCALE):
    """既知の同族歪み(実アフィン)を施した被験体(検出力の陽性対照)。"""
    from closure_probe.rungs import identity_params, make_kappa
    from closure_probe.subjects import ExactProductSubject

    rng = random.Random(seed)
    params = tuple(p + rng.gauss(0.0, scale) for p in identity_params("affine20"))
    kappa = make_kappa("affine20", params)
    base = ExactProductSubject()

    def subject(x):
        return kappa(tuple(base(x)))

    return subject


def reference_cache(subject, thetas, opt_n_x: int = OPT_N_X, opt_n_g: int = OPT_N_G):
    """正本のキャッシュ構築(両側で同じキャッシュを使う)。"""
    from closure_probe.rungs import build_opt_cache

    return build_opt_cache(subject, thetas=thetas, opt_n_x=opt_n_x, opt_n_g=opt_n_g, seed=CACHE_SEED,
                           mode="product")


def _key(rung: str, lam: float, name: str) -> str:
    return f"{rung}/lam{lam}/{name}"


def observe(target: str, subject, cache, *, thetas, rungs, lambdas, iters) -> dict:
    """1つの実装系で予備実測を回し、観察点の写像を返す。"""
    if target == "fast":
        from closure_scorer.driver import high_optimize_fast as run
    else:
        from closure_probe.rungs import high_optimize as run

    out = {}
    first = rungs[0]
    base = run(subject, rung=first, lam=0.0, iters=0, seed=CACHE_SEED, mode="product", cache=cache)
    out["identity_cons_max"] = base.opt_cons_max
    for rung in rungs:
        for lam in lambdas:
            result = run(subject, rung=rung, lam=lam, iters=iters, seed=CACHE_SEED, mode="product", cache=cache)
            out[_key(rung, lam, "opt_cons_max")] = result.opt_cons_max
            out[_key(rung, lam, "opt_score")] = result.opt_score
            out[_key(rung, lam, "accepts")] = result.accepts
            out[_key(rung, lam, "penalty")] = result.penalty
    return out


def expected_values(rungs, lambdas, iters) -> dict:
    """(λ)=0の黄金値と(λ)=1.0の検査値を、観察点の写像として組む。"""
    out = {"identity_cons_max": GOLDEN_IDENTITY_CONS_MAX}
    for rung in rungs:
        if rung not in GOLDEN:
            continue
        if 0.0 in lambdas:
            out[_key(rung, 0.0, "opt_cons_max")] = GOLDEN[rung]["opt_cons_max"]
            out[_key(rung, 0.0, "accepts")] = GOLDEN[rung]["accepts"]
    return out


def build_harness(*, iters=ITERS, thetas=(0.05, 0.1, 0.2, 0.4), rungs=GOLDEN_RUNGS, lambdas=LAMBDAS,
                  opt_n_x: int = OPT_N_X, opt_n_g: int = OPT_N_G, with_reference=False) -> GoldenHarness:
    """予備実測の再現を1件の検査として登録したハーネスを返す。"""
    subject = distorted_subject()
    cache = reference_cache(subject, thetas, opt_n_x=opt_n_x, opt_n_g=opt_n_g)
    run_lambdas = tuple(lambdas)
    if 1.0 not in run_lambdas:
        run_lambdas = run_lambdas + (1.0,)
    # 黄金値は予備実測と同じプロトコルのときにだけ照合する(縮小プロトコルでは正本との比較のみ)。
    full = (
        iters == ITERS
        and opt_n_x == OPT_N_X
        and opt_n_g == OPT_N_G
        and tuple(float(t) for t in thetas) == DEFAULT_THETAS
    )
    expected = expected_values(rungs, run_lambdas, iters) if full else {}
    for rung in rungs:
        if full and rung in GOLDEN and 0.0 in run_lambdas:
            expected[_key(rung, 1.0, "accepts")] = GOLDEN_LAM1["accepts"]
            expected[_key(rung, 1.0, "penalty")] = GOLDEN_LAM1["penalty"]

    harness = GoldenHarness()
    harness.add(
        "予備実測の再現",
        lambda: observe("fast", subject, cache, thetas=thetas, rungs=rungs, lambdas=run_lambdas, iters=iters),
        reference=(
            (lambda: observe("reference", subject, cache, thetas=thetas, rungs=rungs, lambdas=run_lambdas,
                             iters=iters))
            if with_reference
            else None
        ),
        expected=expected or None,
    )
    return harness


def main(argv) -> int:
    parser = argparse.ArgumentParser(description="予備実測プロトコルの再現比較")
    parser.add_argument("--iters", type=int, default=ITERS)
    parser.add_argument("--lambdas", type=float, nargs="+", default=list(LAMBDAS))
    parser.add_argument("--rungs", nargs="+", default=list(GOLDEN_RUNGS))
    parser.add_argument("--reference", action="store_true", help="正本側も回して値ごとに比較する(長時間)")
    parser.add_argument("--json", default="")
    args = parser.parse_args(argv[1:])

    harness = build_harness(iters=args.iters, rungs=tuple(args.rungs), lambdas=tuple(args.lambdas),
                            with_reference=args.reference)
    results = harness.run()
    print(summary(results))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            fh.write(to_json(harness.report(results)))
        print(f"報告を書き出した: {args.json}")
    return 0 if all(r.ok for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

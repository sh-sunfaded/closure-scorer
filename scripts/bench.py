"""性能ゲート: 部品スコア評価の壁時間を正本と高速で計測する。(SPEC)第6節(T8)。

条件は(hidden384)・反復800(標本40掛ける30・掃引角4)。ゲートは
「部品スコア評価の壁時間で10倍以上」。スコア評価が部品の84%を占めるという
プロファイリング実測((SPEC)第0節)が目標の根拠である。

使い方(リポジトリ根から):
    python3 scripts/bench.py                       # 既定(部品の評価50回と駆動800反復)
    python3 scripts/bench.py --calls 10 --gate 10  # 縮小((CI)向けの軽い条件)
    python3 scripts/bench.py --driver-only
    python3 scripts/bench.py --json /tmp/bench.json
"""
import argparse
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
_CLOSURE_PROBE = os.environ.get("CLOSURE_PROBE_PATH") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "closure-probe"
)
if os.path.isdir(os.path.join(_CLOSURE_PROBE, "closure_probe")):
    sys.path.insert(0, os.path.abspath(_CLOSURE_PROBE))

# ゲートの下限(倍)。
GATE = 10.0
RUNG = "hidden384"
ITERS = 800
CALLS = 50
SEED = 9800
SUBJECT_SEED = 123
SUBJECT_SCALE = 0.1
THETAS = (0.05, 0.1, 0.2, 0.4)
OPT_N_X = 40
OPT_N_G = 30
PROPOSAL_SEED = 20261204
PROPOSAL_STEP = 0.15


def distorted_subject(seed: int = SUBJECT_SEED, scale: float = SUBJECT_SCALE):
    """既知の同族歪み(実アフィン)を施した被験体(予備実測と同じ作り)。"""
    from closure_probe.rungs import identity_params, make_kappa
    from closure_probe.subjects import ExactProductSubject

    rng = random.Random(seed)
    params = tuple(p + rng.gauss(0.0, scale) for p in identity_params("affine20"))
    kappa = make_kappa("affine20", params)
    base = ExactProductSubject()

    def subject(x):
        return kappa(tuple(base(x)))

    return subject


def build_cache(subject, thetas=THETAS, opt_n_x: int = OPT_N_X, opt_n_g: int = OPT_N_G):
    """正本のキャッシュ構築(両側で同じキャッシュを使う)。"""
    from closure_probe.rungs import build_opt_cache

    return build_opt_cache(subject, thetas=thetas, opt_n_x=opt_n_x, opt_n_g=opt_n_g, seed=SEED, mode="product")


def proposals(rung: str, count: int):
    """両側で同じ提案列(計測の外で作る)。"""
    from closure_scorer.layers import identity_params

    rng = random.Random(PROPOSAL_SEED)
    pid = identity_params(rung)
    return [tuple(p + rng.gauss(0.0, PROPOSAL_STEP) for p in pid) for _ in range(count)]


def measure_score_component(rung: str = RUNG, calls: int = CALLS, cache=None, params=None) -> dict:
    """部品スコア評価の壁時間(正本と高速)。戻り値に倍率を含む。"""
    from closure_probe.rungs import _score_parts, identity_distance, make_kappa
    from closure_probe.verdict import NONTRIVIAL_RATIO_FLOOR as FLOOR
    from closure_scorer.closure_probe_adapter import GaugeScorer

    if cache is None:
        cache = build_cache(distorted_subject())
    if params is None:
        params = proposals(rung, calls)
    thetas = tuple(float(t) for t in sorted(cache.keys()))
    scorer = GaugeScorer(rung=rung, lam=0.0, thetas=thetas, cache=cache)

    def reference_score(p):
        kappa = make_kappa(rung, p)
        # (_score_parts)の3値目は早期棄却の有無(ここは完全評価なので常に(False))。
        cons_max, ratio_min, _ = _score_parts(kappa, cache, thetas)
        if ratio_min < FLOOR:
            return float("inf"), cons_max, ratio_min
        return cons_max + 0.0 * identity_distance(rung, p), cons_max, ratio_min

    t0 = time.perf_counter()
    for p in params:
        reference_score(p)
    reference_seconds = time.perf_counter() - t0

    t0 = time.perf_counter()
    for p in params:
        scorer.score(p)
    fast_seconds = time.perf_counter() - t0

    ratio = reference_seconds / fast_seconds if fast_seconds > 0 else float("inf")
    return {
        "rung": rung,
        "calls": len(params),
        "reference_seconds": round(reference_seconds, 3),
        "fast_seconds": round(fast_seconds, 4),
        "reference_ms_per_call": round(1000.0 * reference_seconds / len(params), 2),
        "fast_ms_per_call": round(1000.0 * fast_seconds / len(params), 3),
        "ratio": round(ratio, 1),
    }


def measure_driver(rung: str = RUNG, iters: int = ITERS, cache=None) -> dict:
    """駆動全体(焼きなまし)の壁時間(正本と高速)。参考値として報告する。"""
    from closure_probe.rungs import high_optimize
    from closure_scorer.driver import high_optimize_fast

    subject = distorted_subject()
    if cache is None:
        cache = build_cache(subject)

    t0 = time.perf_counter()
    ref = high_optimize(subject, rung=rung, lam=0.0, thetas=THETAS, iters=iters, seed=SEED, mode="product",
                        cache=cache)
    reference_seconds = time.perf_counter() - t0

    t0 = time.perf_counter()
    fast = high_optimize_fast(subject, rung=rung, lam=0.0, thetas=THETAS, iters=iters, seed=SEED,
                              mode="product", cache=cache)
    fast_seconds = time.perf_counter() - t0

    same = (ref.opt_score, ref.opt_cons_max, ref.opt_ratio_min, ref.accepts, ref.penalty,
            tuple(ref.params)) == (
        fast.opt_score, fast.opt_cons_max, fast.opt_ratio_min, fast.accepts, fast.penalty, tuple(fast.params))
    ratio = reference_seconds / fast_seconds if fast_seconds > 0 else float("inf")
    return {
        "rung": rung,
        "iters": iters,
        "reference_seconds": round(reference_seconds, 2),
        "fast_seconds": round(fast_seconds, 3),
        "ratio": round(ratio, 1),
        "values_identical": same,
    }


def main(argv) -> int:
    parser = argparse.ArgumentParser(description="部品スコア評価の性能ゲート")
    parser.add_argument("--rung", default=RUNG)
    parser.add_argument("--calls", type=int, default=CALLS)
    parser.add_argument("--iters", type=int, default=ITERS)
    parser.add_argument("--gate", type=float, default=GATE)
    parser.add_argument("--driver-only", action="store_true")
    parser.add_argument("--component-only", action="store_true")
    parser.add_argument("--json", default="")
    args = parser.parse_args(argv[1:])

    report = {"gate": args.gate, "ok": True}
    if not args.driver_only:
        component = measure_score_component(rung=args.rung, calls=args.calls)
        report["component"] = component
        report["ok"] = report["ok"] and component["ratio"] >= args.gate
        print(
            f"部品スコア評価({component['rung']}・{component['calls']}回): "
            f"正本 {component['reference_seconds']} 秒 / 高速 {component['fast_seconds']} 秒 "
            f"= {component['ratio']} 倍(ゲート {args.gate} 倍)"
        )
    if not args.component_only:
        driver = measure_driver(rung=args.rung, iters=args.iters)
        report["driver"] = driver
        print(
            f"駆動全体({driver['rung']}・反復{driver['iters']}): "
            f"正本 {driver['reference_seconds']} 秒 / 高速 {driver['fast_seconds']} 秒 "
            f"= {driver['ratio']} 倍、値の一致 {driver['values_identical']}"
        )
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2, sort_keys=True)
        print(f"報告を書き出した: {args.json}")
    print("ゲート: " + ("合格" if report["ok"] else "不合格"))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

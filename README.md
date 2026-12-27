# (closure-scorer)

## 概要

- 親プロジェクト(closure_probe)(https://github.com/sh-sunfaded/closure-probe)の焼きなまし(high_optimize)のうち、
  **スコア評価の部分だけ**を(C++)に移した(pip)パッケージ。プロファイリング実測で部品の84%を占めていた
  (kappa)適用と、掃引角ごとの一貫性・較正比の集計が対象。
- **(bit)同一契約**: 演算順序を1つも変えず、(FMA)の合同を禁じ、(python)正本と最下位の(bit)まで
  同じ数値を返す。契約の全文は([SPEC.md](SPEC.md))第3節。
- **前提依存**: 改名枝では(closure_probe)が(closure-scorer>=0.1.0)を依存に持つ形へ移行する(2026-12-27の改名。旧決定21の依存関係を引き継ぐ)。
  評価の既定は(python)正本で、高速経路は引数で明示する。
- **層構成**: (L0)代数コア(汎用)、(L1)ゲージ評価エンジン(半汎用)、(L2)(closure_probe)アダプタ(専用)、
  黄金検収ハーネス(道具)の4部。
- 実装仕様の正本は([SPEC.md](SPEC.md))(版(v0.9)。採決状況・タスク列(T1〜T9)・黄金検収チェーン)。

## 責任境界(何を移し、何を残すか)

| 担当 | 中身 |
|---|---|
| (C++)へ移す | キャッシュの取り込み、ゲージ写像(kappa)の適用11段、掃引角ごとの一貫性と較正比の集計(中央値を含む)、較正比ガードと罰項の加算、早期棄却 |
| (python)に残す | 提案乱数((random.Random)と(gauss))、歩幅の減衰、受理判定とループ、キャッシュの構築、測定(measure_full)、報告の組立と丸め((round(x, 6))) |

この境界は汎用化の対象外である(第2節)。乱数の(C++)再実装はしない。

## 現在の状態

- 仕様は **(v0.9)** で確定(2026-12-27の改名とM1-h対応を反映)。
- **旧名(nichika)への統合は実装・検収済み**(決定20)。実装コミットは(81836bf)、前提依存化は(3aa449e)。当時の(M1-h)本測定では旧8段が(scorer)経路、補間3段は評価器が未対応のため(python)正本だった。
- **現行は11段に対応**。(linear12)・(linear14)・(affine18)を追加し、(run)52123870621で(Python)3.10/3.12の各70試験を実行し、1件の(skip)を除いて全て成功した。(C++)ビルド・(import)・縮小プロトコルの(bit)同一、文言検査、性能ゲートを確認済み。全プロトコル比較を担う(full)(job)は(skip)されたため、全プロトコルの(bit)同一は未検証。(closure-probe)側の(M1H)評価経路は(python)のまま維持。
- **旧実装は(T1)〜(T9)完了**(2026-12-05に知識側へ反映済み)。改名とM1-h対応はドラフト(PR)の(CI)で確認し、日付付きの旧8段の決定・実装記録・測定結果は保持する。
- **公開状況**: 2026-12-05に旧配布名(nichika-scorer)の版(0.1.0)を(PyPI)へ公開済み。新配布名(closure-scorer)は2026-12-27時点で未公開。(PyPI)が404を返すことを確認済み。新名の公開とタグ(push)は別の本人承認が必要。
- 改名・再封印の証跡は親(repo)の(RENAME-RESEAL-2026-12-27.md)に置く。日付付きの旧決定と公開実績は旧名のまま保持する。

## 必要環境

- (python)3.10以降と(C++)コンパイラ(g++等)。(CPython)開発ヘッダが要る。
- (numpy)は依存にしない(キャッシュの受け渡しは(array)と(bytes))。
- 黄金検収には(closure_probe)の(clone)が要る。**テストは(import)のみ**で、変更も push もしない。

## 導入

配布物は **(sdist)のみ**(決定18)。(pip)は導入側の機械で(C++)拡張をビルドするため、
(C++)コンパイラ(g++等)と(CPython)開発ヘッダが要る。

新配布名(closure-scorer)は公開前なので、現時点では下の命令は使えません。公開後の導入命令です。

```
pip install closure-scorer
```

**機械差の注意**: (bit)同一は機械毎の性質であり、配布物の数値は導入機械で黄金試験を
走らせるまで保証されない((SPEC.md)第3節・第7節)。(tests)と(scripts)は(sdist)にも
同梱している((MANIFEST.in))。黄金検収の手順は下の「(devhost)(実機)での手順」と同じである。

**(PyPI)配布物での往復検証**: (pip)で導入した配布物そのものを照合するには、導入済みの(python)で
本(repo)の(scripts/golden_preflight.py)を走らせる。(golden_preflight)は(repo)の根を(sys.path)の
末尾へ足すだけなので(決定19)、(pip)導入済みの(closure_scorer)がそのまま照合対象になる。

```
python3 -m venv .venv-pypi
.venv-pypi/bin/pip install closure-scorer
.venv-pypi/bin/python scripts/golden_preflight.py
```

(repo)からの導入・開発用のローカルビルドは次のとおり。

```
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip setuptools wheel
.venv/bin/pip install -e .
```

ビルド旗は(setup.py)が明示する。演算順序の保存のため **(-O2 -ffp-contract=off)** が必ず付き、
(-ffast-math)系の旗は使わない。確認は次の通り。

```
.venv/bin/python setup.py build_ext --inplace --force 2>&1 | grep -o "\-O[0-9] \-ffp-contract=off"
```

## 使い方

### 1. 駆動の置き換え((high_optimize_fast))

(rungs.high_optimize)と同じ引数・戻りを持つ。提案ループと乱数は(python)のままで、
スコア評価だけが(C++)になる。結果は(closure_probe)の(HighOpt)と同じ欄に、丸め前の生値を4つ加えた
(dataclass)である。

```
from closure_probe.measure import DEFAULT_THETAS
from closure_probe.rungs import build_opt_cache, identity_params, make_kappa
from closure_scorer import high_optimize_fast

cache = build_opt_cache(subject, thetas=DEFAULT_THETAS, opt_n_x=40, opt_n_g=30, seed=9800)
opt = high_optimize_fast(subject, rung="hidden384", lam=0.0, thetas=DEFAULT_THETAS, iters=800,
                         seed=9800, cache=cache)
print(opt.opt_score, opt.opt_cons_max, opt.opt_ratio_min, opt.accepts, opt.penalty)
print(opt.opt_score_raw, opt.penalty_raw)   # 丸め前の生値
```

キャッシュを渡さない場合は(python)側で構築する((build_opt_cache)の写し。標本の乱数列まで正本と同じ)。

### 2. スコア評価器((GaugeScorer))を直接使う

キャッシュを(C++)側メモリに保持し、1提案ごとに反復呼び出す。入口は2つに分かれている(決定12)。

- **(score(params))**: 常に完全な3値((score, cons_max, ratio_min))を返す。早期棄却をしない。
  黄金検収の照合対象はこの入口。
- **(decide(params, best))**: 受理判定のための入口。(best)を下回る見込みが立った時点で
  残りの掃引角を打ち切る(早期棄却=案(A))。**受理判定は(score)からの判定と変わらない**。
  棄却された提案の値は駆動の出力に現れない。

```
from closure_scorer import GaugeScorer, identity_params

scorer = GaugeScorer(rung="hidden192", lam=0.1, thetas=(0.05, 0.1, 0.2, 0.4), cache=cache)
params = identity_params("hidden192")
score, cons_max, ratio_min = scorer.score(params)
score, cons_max, ratio_min = scorer.decide(candidate, best=score)   # 早期棄却あり
print(scorer.aborts())                                            # 打ち切りの回数(観察用)
```

意味論は(rungs)の(score)閉包と同じ。(ratio_min < 0.05)なら(score)は(inf)、それ以外は
(cons_max + lam*penalty)。ゼロノルムで(normalize)が失敗する提案は(ValueError)を送出する
((closure_probe)と同じく棄却扱い)。

### 3. 部品の素の関数((L0)・(L1))

全て正本と(bit)一致する((L0)は(closure_probe/quat.py)・(capacity.py)、一部は(statistics))。

```
import closure_scorer as ns

ns.qmul((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0))    # 四元数の積
ns.normalize((2.0, 0.0, 0.0, 0.0))
ns.median([1.0, 2.0, 3.0])                               # (statistics.median)の意味論
ns.consistency_of(deltas)                                # (capacity._consistency_of)
ns.nontriv_ratio(deltas, 0.2)                            # (capacity._nontriv_ratio)
ns.calib_denom(0.2)                                      # 較正比の分母(掃引角ごとに1回)
ns.identity_distance(params, ns.identity_params("hidden24"))

spec = ns.rung_spec("hidden96x2")                        # 3様式の宣言データ
ns.n_params("hidden96x2")
ns.kappa_eval(spec, ns.identity_params("hidden96x2"), (1.0, 0.0, 0.0, 0.0))
ns.RUNGS                                                 # (closure_probe)の11段の初期値セット
```

### 4. 黄金検収ハーネス(道具)

「照合対象の関数と黄金値の組」を登録して走らせる(決定10)。値は(bit)単位で比べる
((倍精度)は(byte)列、(-0.0)と(0.0)も区別)。

```
from closure_scorer.harness import GoldenHarness, summary, to_json

harness = GoldenHarness()
harness.add(
    "部品の照合",
    lambda: {"cons": ns.consistency_of(deltas)},                  # 照合対象(高速側など)
    reference=lambda: {"cons": ref_consistency(deltas)},          # 正本(あれば)
    expected={"cons": 0.0},                                       # 黄金値(pinned)
)
results = harness.run()
print(summary(results))
open("report.json", "w", encoding="utf-8").write(to_json(harness.report(results)))
```

## 公開面の一覧

| 名前 | 層 | 内容 |
|---|---|---|
| (qmul)(qconj)(qnorm)(qinv)(qdist)(normalize)(qmean) | (L0) | (quat.py)の(bit)同一実装 |
| (sum_floats) | (L0) | (sum)の浮動小数の畳み込みの(bit)同一実装 |
| (median) | (L0) | (statistics.median)の意味論 |
| (consistency_of)(nontriv_ratio)(calib_denom) | (L0) | 一貫性・較正比・較正点 |
| (identity_distance) | (L0) | 罰項の恒等距離 |
| (RUNGS)(rung_spec)(n_params)(identity_params)(kappa_eval) | (L1) | 段の宣言データと(kappa)の評価 |
| (GaugeScorer) | (L2) | (score)(decide)(aborts) |
| (DEFAULT_THETAS)(EPS)(NONTRIVIAL_RATIO_FLOOR) | (L2) | プロトコル定数のピン留め |
| (high_optimize_fast)(HighOptResult)(build_opt_cache) | (L2) | 駆動と結果、キャッシュの構築 |
| (harness.GoldenHarness)(summary)(to_json)(bits) | 道具 | 黄金検収の登録と実行、報告 |

## 層構成とファイル

```
closure_scorer/
  __init__.py         公開面
  layers.py           (L1) 3様式の宣言データと(closure_probe)の11段の初期値セット
  _core.cpp           (L0)(L1)(L2)の(C++)本体((bit)同一の照合対象を1ファイルに集約)
  closure_probe_adapter.py  (L2) キャッシュの取り込み・(score)と(decide)・定数のピン留め
  driver.py           (L2) (high_optimize_fast)と(build_opt_cache)(乱数と制御は(python))
  harness.py          黄金検収ハーネス(道具)
tests/                黄金検収テスト(縮小プロトコル。フルは環境変数で)
scripts/              kensa.py・golden_preflight.py(本丸黄金)・bench.py(性能ゲート)
.github/workflows/    ci.yml・publish.yml((PyPI)公開)
MANIFEST.in           (sdist)の同梱物の追加分((SPEC.md)・(tests)・(scripts))
```

## 検収の道具((scripts))

| コマンド | 用途 | 目安 |
|---|---|---|
| `python3 scripts/kensa.py` | 文言検査(括弧退避・簡体字・全角英数・ダッシュ) | 1秒 |
| `python3 scripts/golden_preflight.py` | 本丸黄金。予備実測の再現を黄金値と照合(高速側のみ) | 約7秒 |
| `python3 scripts/golden_preflight.py --reference` | 正本側も回して値ごとに比較 | 数十分 |
| `python3 scripts/bench.py` | 性能ゲート(部品の評価50回と駆動800反復) | 約8分 |
| `python3 scripts/bench.py --calls 10 --component-only` | 縮小条件の性能ゲート((CI)向け) | 約5秒 |

## devhost(実機)での手順

(NixOS)の実機で(venv)を作り、ローカルビルドして検収を回す手順。

1. 正本(closure_probe)を本(repo)の隣に(clone)する(テストの(import)用。固定(rev)は(ci.yml)・
   (publish.yml)と同じ)。

```
git clone https://github.com/sh-sunfaded/closure-probe.git ../closure-probe
git -C ../closure-probe checkout b0b998a4
```

2. (venv)を作り、編集可能モードでビルドする((CPython)開発ヘッダが入った(python)を使う)。

```
python3 -m venv .venv
.venv/bin/pip install -e .
```

3. テスト・文言検査・黄金検収・性能ゲートを順に走らせる。テストは正本を(CLOSURE_PROBE_PATH)で指すか、
   隣の(clone)を自動で見つける。

```
CLOSURE_PROBE_PATH=../closure-probe .venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/kensa.py
.venv/bin/python scripts/golden_preflight.py
.venv/bin/python scripts/bench.py
```

4. フルプロトコル(反復800)の正本比較まで回す場合は環境変数で解禁する。

```
CLOSURE_PROBE_PATH=../closure-probe CLOSURE_SCORER_FULL=1 .venv/bin/python -m unittest discover -s tests -v
```

## (CI)の構成

- 通常の(push)/ (pull_request): (python)3.10と3.12で「縮小プロトコルのテスト(黄金検収込み)」、
  文言検査、縮小条件の性能ゲート。
- (workflow_dispatch)(入力(full)が真): 本丸黄金(黄金値)、**漸近段4段と(λ)0/0.01/0.1の12組**の
  正本比較、性能計測。報告(JSON)を成果物に載せる。
- タグ(v*)の(push): (publish.yml)が発火する(決定18)。(sdist)のビルド、配布物からの
  黄金試験、(twine check)、(Trusted Publishing((environment)=(pypi)))を1本で回す。
- どの段でもビルド旗((-O2 -ffp-contract=off)、(-ffast-math)系の不在)を機械的に確認する。

## 黄金値(予備実測の再現)

同族歪み(実アフィン・乱数種123・倍率0.1)+標本40掛ける30・乱数種9800・反復800。

| 観察点 | 黄金値 |
|---|---|
| 恒等段の一貫性 | 0.125046 |
| (hidden192) | 0.06775(受理23) |
| (hidden384) | 0.066451(受理24) |
| (hidden96x2) | 0.083079(受理9) |
| (hidden192x2) | 0.086685(受理12) |
| (λ)=1.0 | 受理0・罰項0 |

実測(devhost): 部品スコア評価で**160.2倍**(1回341.89ミリ秒から2.134ミリ秒)、
駆動全体で**467.7倍**(281.13秒から0.601秒)、値は正本と全一致。

## 既知の限界と注意

- **(bit)同一は機械毎**。(sqrt)は命令、(sin)は(glibc)の(libm)に依存するため、
  クロスプラットフォームの同一は保証しない。黄金試験は実行機械ごとに走らせる。
- **正本と同じ(python)版で比較する**。(CPython)3.12以降の(sum)は浮動小数に対して
  (Neumaier)の補償和であり、3.12未満は左結合である。本パッケージは版で分岐するので、
  黄金試験の両側は同じ版で走らせる。
- **式で書かれた和は左結合のまま写す**。(quat.rand_pure_unit)のノルムは(sum)ではなく式で、
  正本は左結合である。ここを(Neumaier)の補償和で書くと3.12以降は最下位の(bit)が約1割の件で
  ずれる(2026-12-04に検出して訂正済み。影響するのは(action)モードのキャッシュ構築だけで、
  (product)モードと黄金値は変わらない)。テストは(rand_pure_unit)単体と(action)モードの
  キャッシュの両方で照合する。
- **早期棄却(案(A))の(python)側の正本は(closure_probe)のコミット(31fd090)で実装済み**(2026-12-04の
  決定13で先行実装。案(B)(部品並列)も同じコミット)。検収側(2026-12-05)で打ち切り条件(2条件・
  掃引角ごとの判定順・比較子・完全評価の入口)が本パッケージの(decide)と全て一致した。
  打ち切り条件を(decide)に置く構成は(SPEC.md)第4節の記述どおりである。
- **統合は旧名で実装済み**((SPEC.md)第8節)。改名枝では(closure_probe)が(closure-scorer)を前提依存とする形へ移行中で、評価の既定は(python)正本、高速経路は引数で明示する。改名後は縮小プロトコルの等価性を(CI)で確認済みで、全プロトコルの等価性は未検証。

## ライセンス

Apache-2.0([LICENSE](LICENSE)を参照)。

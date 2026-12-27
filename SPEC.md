# 仕様書: (C++)ゲージコアパッケージ(closure-scorer) v0.9

2026-12-04作成。本repoの(SPEC.md)が実装仕様の正本であり、採決が起きるたびに第9節を書き換えて版を上げる。設計判断の経緯の恒久記録は(npu-paradigm)知識側が保持する(本repoにはその(v0.3)として初めて置かれ、以後の改版は本書が正本)。本書は単独で完結する。

## 0. 引き継ぎ文脈

- 親プロジェクトは(closure_probe)(https://github.com/sh-sunfaded/closure-probe)。閉包テスト(M1)の実装系で、四元数の合成回帰・作用回帰の被験体に、仮説族ゲージ(kappa)の山登りで一貫性を測る。プロトコルは(repo)の(FREEZE.md)にブロック1〜6で封印済み。
- 2026-12-04〜05の採決で以下を確定済み。
  - 決定7(高速化第一弾)=案A+B。案A=早期棄却(部分スコアが現在値を超えた時点で残り掃引角の計算を打ち切り棄却。決定不変=最大値は部分値以上・罰項は非負。プロトタイプで3条件完全一致・約3.9倍)。案B=部品並列((scripts/drive_m1g.py)に(--jobs))。実装は(M1-g)本測定の結果受け取り後、黄金検収を通してからpush。
  - 決定8=案E((numpy)化)は浮動小数の和の順序が変わり(bit)非同一となるため、(M2)の受理率ベンチ設計時に採決課題として審議。
  - 決定9=(C++)は別途(pip)パッケージで責任分離。(1) nichika本体は純標準ライブラリ堅持(凍結と再現の検収チェーンは(python)正本だけで閉じる)。(2) (C++)スカラ実装((bit)同一型: 演算順序保存+(FMA)合同禁止)は独立パッケージとし、正本(python)との黄金検収(同一乱数種で数値一致)をパッケージ側の責任で保証。(3) nichikaは任意利用(あれば速く、なければ正本で走る)。(M2)採決課題では案Eとこの(C++)パッケージ案を並べて審議。(決定21で(1)と(3)は更新済み)。
  - 決定10(2026-12-04)=層分離構成とハーネス道具化。パッケージは(L0)代数コア・(L1)ゲージ評価エンジン・(L2)nichikaアダプタの3層で構成し、黄金検収ハーネスも道具化して同梱する(詳細と防壁は第2節)。repoは作成済み(本repoがそれ)。
  - 決定11(2026-12-04)=命名。パッケージ名は(nichika-scorer)(repo名・(pip)名。import名は(nichika_scorer)、拡張は(nichika_scorer._core))。仮称(kagami)・hisame・(sumire)は廃案(詳細は第9節)。
  - 決定20(2026-12-05)=(nichika)への採用と統合を確定。(rungs.high_optimize)の(scorer=None)を縫い目とし、切り替えは引数のみ、既定は(python)正本。実装は(81836bf)で完了し、(7af3862)で完了報告を追記。
  - 決定21(2026-12-05)=(nichika)は(nichika-scorer)を前提依存とする(3aa449e)。決定20の任意導入から無条件(import)と(pyproject.toml)の依存宣言へ変更し、純標準ライブラリだけでの(clone)即実行保証は破棄。(python)正本は照合の正本として残す。
  - 改名(2026-12-27)=repoを(closure-probe)/(closure-scorer)へ改名し、配布名・(import)名・(CLI)名・環境変数・アダプタ名を対応表どおりへ統一。互換shimは作らず、日付付きの過去決定は旧名のまま保持する。新配布名の公開とタグpushは別採決。
- プロファイリング実測(hidden192の焼きなまし100反復を(cProfile)): 時間の84%が(kappa)適用。1反復=4800対x両側の9600評価で四元数積(qmul)が3100万回/100反復を支配。受理率は約3%で、97%の提案が全額計算のまま棄却されている。この84%を(C++)に移すのが本計画。
- 現在の状態: 旧実装は(T1)〜(T9)が完了し、旧配布名(nichika-scorer)の版(0.1.0)は(PyPI)公開済み。改名枝は(closure-probe)/(closure-scorer)へ識別子を移し、M1-hの補間3段を(scorer)へ追加した現行11段構成。新配布名(closure-scorer)は未公開。改名後のC++ビルド・(import)と縮小プロトコルの(bit)同一はdraft PRの(CI)で確認済みで、全プロトコルの比較は未検証。本仕様書は(v0.9)。

## 1. 目的と非目標

目的(本書が完成形とするもの):

- (C++)拡張によるスコア評価器(scorer)を提供する(pip)パッケージを作る。closure_probeの焼きなまし(high_optimize)のスコア計算を、(bit)同一を保ったまま置き換え、実測で有意な高速化(目標: 部品全体で10倍以上)を得る。
- (bit)同一契約(第3節)と黄金検収(第7節)を、パッケージ側の責任として完備する。closure_probeの正本(python)と、同一入力・同一乱数種で数値が最下位bitまで一致することを検証で証明する。

非目標(やらないこと):

- (closure_probe)本体の数値意味論を書き換えない。統合は薄い縫い目のみ(第8節)。決定21で(closure-scorer)は前提依存となり、純標準ライブラリだけでの(clone)即実行保証は破棄済み。(python)正本は照合の正本として残す。
- 提案乱数の(Mersenne Twister)や(random.gauss)の(C++)再実装はしない(第2節で理由を述べる)。
- (numpy)化はしない(決定8で(M2)時に別途審議)。
- 測定本体(measure_full)や被験体学習の高速化は第一スコープ外とする(測定は段ごとに1回で、焼きなましの800反復と桁違いに軽い。見込みは第9節の2に記す)。

## 2. 責任境界とAPI設計

### 層構成(決定10、2026-12-04採決)

汎用化は「層の分離」で行う。数値の中身は1つも変えず、依存の向きを下向きに束ね直す。下の層ほど汎用、上の層ほど専用。

- (L0) 代数コア(汎用): 四元数の積・共役・正規化・逆数・平均、左結合の和、中央値、一貫性・較正比の素朴部品。契約は演算順序の明文化のみで、closure_probeへの言及を含まない。(Scharnhorst)や(mocap)の四元数推論線、(QCNN)外伝への持ち出しもこの層から行う。
- (L1) ゲージ評価エンジン(半汎用): 層構成(アフィン段・単隠れ・2層隠れの3様式)と掃引角・罰項係数・ガード下限を宣言データとして受け取り評価する。段名はデータに降格し、closure_probeの11段は宣言の初期値セットの1つ。データで差し替えられるのは構成のみで、演算の順序や畳み込みの向きは正本どおり固定。
- (L2) closure_probeアダプタ(専用): キャッシュの(dict)形式、score閉包の意味論、駆動、黄金値、プロトコル定数(ガード下限0.05・既定掃引角・EPS)のピン留め。決定9の責任(正本(python)との黄金検収)の住所はここで、汎用化しない。定数をデータ渡しにすると間違って変えられるので、アダプタ側でピン留めする。
- 黄金検収ハーネス(道具、汎用): 単位黄金・駆動黄金・本丸黄金・性能ゲートを「照合対象の関数と黄金値の組」として差し替えられる道具にする。closure_probeが最初の顧客で、(M2)受理率ベンチと(measure_full)の(C++)化(未決5)が次の顧客。

防壁(汎用化が(bit)同一を食わないための線。いずれも採決済み):

- 演算順序を抽象で変えない。「浮動小数の式を速くする」ジェネリックな仕組みは作らない。
- 乱数と制御は(python)堅持。既存の責任境界は汎用化の対象外。
- クロスマシンの(bit)同一は保証しない。機械毎の黄金試験は不変。

### 責任境界とAPI

原則: 乱数と制御は(python)に留め、数値の集中箇所だけを(C++)に移す。

- (python)側に留めるもの: 提案乱数((random.Random)と(gauss)。再実装は(CPython)の内部挙動(ガウス対の片側キャッシュなど)まで正本化する必要があり、リスクに見合わない)、歩幅の減衰計算、受理判定とループ、キャッシュ構築(build_opt_cache。被験体(MLP)の前向き評価を含む)、測定(measure_full)、報告の組立と丸め。
- (C++)に移すもの: スコア評価の全体。すなわち(1) キャッシュの取り込み(1回)、(2) (kappa)適用(affine20・単隠れ・2層隠れの全段)、(3) 掃引角ごとの一貫性と較正比の集計(中央値を含む)、(4) 較正比ガードと罰項の加算、(5) 案Aの早期棄却。
- APIの形: スコア評価器オブジェクト((L2)の公開面で、内部は(L1)の宣言と(L0)の演算を使う)。キャッシュを(C++)側メモリに保持し、1提案ごとに反復呼び出す。

```
import closure_scorer

scorer = closure_scorer.GaugeScorer(
    rung="hidden192",          # 段名。closure_probeのPARAMS_BY_RUNGと同じ11段
    lam=0.1,                   # 恒等減衰の係数
    thetas=(0.05, 0.1, 0.2, 0.4),
    cache=cache,                # closure_probe.build_opt_cacheの戻り値そのまま
)
score, cons_max, ratio_min = scorer.score(params)
# 戻りは(closure_probe.rungs)の(score)閉包と同一の意味論:
#   ratio_min < 0.05 なら score=inf、それ以外は cons_max + lam*penalty
# (score)は常に完全な3値を返す(早期棄却をしない)。黄金検収の照合対象はこの入口。
score, cons_max, ratio_min = scorer.decide(params, best)
# (decide)が案Aの早期棄却の入口(決定12)。(best)を下回る見込みが立った時点で打ち切り、
# 受理されない提案では暫定値を返す((score)は(best)以上)。受理される提案は必ず完全な3値で、
# 判定は(score)からの判定と変わらない。
# ゼロノルムで(normalize)が失敗する提案は(ValueError)を投げる(closure_probeと同じく棄却扱い)。
```

- キャッシュの渡し方: (dict)をそのまま受けて内部で平坦化する(4掃引角x30群x40対x2四元数x4成分=38400倍精度。1部品あたり1回で、変換コストは無視できる)。パックには(array('d'))を使う((numpy)非依存を守る)。
- アダプタと駆動系: パッケージは(python)側の駆動関数(high_optimize_fast)も持つ。提案ループ・乱数・(HighOpt)の組立は(python)のままで、(rungs.high_optimize)と同じ引数と戻りを持つ。黄金検収はこの駆動関数を正本と突き合わせる。

## 3. (bit)同一契約

契約: 同一入力・同一機械・同一タスクにおいて、(C++)スコア評価は(python)正本と最下位bitまで一致する。これを破る実装上の自由は認めない。

- 演算: 全て(IEEE 754)の(double)。加減乗除は文で書いた順序を1つも並べ替えない。和の畳み込み(sum)は(python)の左結合(0から順に+=)をそのまま写す。
- 訂正((T1)実装時・2026-12-04): 上項の「(sum)は左結合」は(CPython)3.12以降では成り立たない。3.12以降の(sum)は浮動小数に対して(Neumaier)の補償和(改良(Kahan-Babuska))を使う((cpython)の(Python/bltinmodule.c)の(CompensatedSum)が正本)。(quat.qnorm)・(quat.qinv)・(rungs.identity_distance)の和はこの意味論で写し、3.12未満の実行系では左結合として版で分岐する。明示の(+=)で書かれた和((qmean)の蓄積、(rungs._score_parts)の(cons_max)・(ratio_min))は左結合のまま。
- 禁止: (FMA)の合同((a*b+c)の融合。コンパイラに(-ffp-contract=off)を明示する)、(-ffast-math)・(-Ofast)・並べ替えを許す浮動小数オプション一式、(x87)の過剰精度(ターゲットは(x86-64)の(SSE2)以降で、これは自動的に満たされる)。
- (sqrt)と(sin): (x86-64)では(sqrt)は(sqrtsd)命令に落ちて(python)の(math.sqrt)と同一。(sin)は(glibc)の(libm)を(python)も(C++)も呼ぶので同一機械では一致。クロスプラットフォームの(bit)同一は保証しない(検収は機械毎の黄金試験で行う。第7節)。
- (ReLU)のクランプ: (python)は(if r < 0.0: r = 0.0)であり、(-0.0)は負でないのでそのまま通る。(C++)も同じ比較で写す((fmax)は使わない)。
- 中央値: (statistics.median)の意味論を写す。偶数個なら昇順ソートの中央2要素の((a+b)/2)。素朴な(quickselect)は順序が違うので使わない。
- 失敗の伝播: (normalize)のゼロノルム(1e-300未満)は(ValueError)で、提案は棄却(スキップ)される。(C++)は失敗を(Python)例外へ昇格させ、駆動側で同じスキップを取る。
- 丸め: (HighOpt)の(round(x, 6))は(python)側のまま行う((C++)に持ち込まない)。

この契約の意味: 高速化と凍結再現が両立するのは、演算順序を保存するスカラ(C++)だけである((numpy)は和の順序が変わる)。決定9の技術的根拠はここにある。

## 4. ホットパスの正本仕様(写す対象)

正本は(closure_probe)のrepoのソースそのもの(仕様書作成時点の(tip)は(ff942a1)、以後のpushで変わる。実装開始時に必ず最新の(closure_probe/quat.py)・(rungs.py)・(capacity.py)・(measure.py)・(verdict.py)を開いて本文と突き合わせること。本節は導線と骨子であり、正本の代わりにはならない)。

書き写す関数と順序(全て(closure_probe)のモジュール・関数名で示す):

- (quat.py): (qmul)((a,b)ともに4組、積の各成分は正本の式の字面どおり。合同禁止の主戦場)、(qconj)、(qnorm)(和は左結合で4成分)、(qinv)(n2は左結合の和、各成分を(n2)で割る。逆数をかけてはいけない)、(qdist)、(normalize)(ノルムが(1e-300)未満なら(ValueError))、(qmean)(和の蓄積は(delta)の並び順、その後(normalize))。
- (rungs.py): (_apply_layer)((unit)の並び順どおりに(t=qmul(w,u))、(r=t+c)の成分ごと加算、負成分のクランプ、(qmul(v,r))、(s)への加算、最後に(normalize)。2層段は層1を通してから層2)、(affine20)の(kappa)(行ごとの内積は書かれた順、(b)を足して(normalize))、(identity_params)・(identity_distance)(罰項。和は左結合)、(_score_parts)(掃引角の並び順どおりに、群ごとの(deltas)=[(qmul(kappa(fgx), qinv(kappa(fx))))]を40個、(consistency)と(ratio)を評価して各群に格納、(cons_max)は(median(cons_vals))との(max)、(ratio_min)は(median(ratio_vals))との(min))、(high_optimize)の(score)閉包(較正比ガードで(inf)、それ以外は(cons_max + lam*penalty))。
- (capacity.py): (_consistency_of)((t=qmean(deltas))、(disp=median(qdist(d,t)))、戻りは(disp / (qdist(t,E) + EPS)))、(_nontriv_ratio)((qdist(t,E) / (2.0*sin(theta/4.0) + EPS)))。
- 定数((measure.py)・(verdict.py)・(rungs.py)から): (EPS=1e-9)、(DEFAULT_THETAS=(0.05, 0.1, 0.2, 0.4))、(NONTRIVIAL_RATIO_FLOOR=0.05)、(E=(1,0,0,0))、(SIGMA_FLOOR=0.01)・(SIGMA_HALFLIFE=100.0)(歩幅。駆動は(python)側だが黄金検収で必要)。
- 段の意味論((rungs.py)): 段名は(linear12)・(linear14)・(affine18)・(affine20)・(hidden24)・(hidden48)・(hidden96)・(hidden192)・(hidden384)・(hidden96x2)・(hidden192x2)の11段。(linear12)・(linear14)・(affine18)は(affine20)ベクトルの先頭12/14/18成分だけを自由成分とし、残りを(affine20)の恒等尾部で補う。(x2)付きは2層で各層の幅は総パラメータの24分の1、それ以外は12分の1。隠れ(unit)は(w,c,v)の3x4成分=12個。(identity_params)は(ReLU)対2(unit)+零で、2層段は各層が同じ並び。アフィン段の恒等初期値は単位行列と零ベクトルの先頭(prefix)を取る。

早期棄却(案A)の正確な意味: スコア評価中、掃引角を1つ処理するごとに(cons_max)の暫定値は単調非減少、(ratio_min)の暫定値は単調非増加である。したがって(1) 暫定の(cons_max + lam*penalty)が(best)以上になった時点で残りの掃引角を打ち切っても受理判定は変わらない、(2) 暫定の(ratio_min)が下限を割った時点で打ち切ってもガード判定は変わらない。罰項は提案で確定する定数なので打ち切り条件に先に組み込める。この2つを(C++)スコア評価の内部ループに組み込む。案Aの(python)実装は(closure_probe)の(31fd090)で実装済みで、本パッケージの(decide)と意味論を厳密に揃えている。

## 5. パッケージ構成と環境

パッケージ(closure-scorer。2026-12-27の改名。repo名は同じ(closure-scorer)、import名は(closure_scorer)):

```
closure-scorer/            # repo名
  pyproject.toml            # (setuptools)。拡張は1つ(closure_scorer._core)
  setup.py                   # (-O2 -ffp-contract=off)を必ず明示
  closure_scorer/
    __init__.py             # 公開面((GaugeScorer)(high_optimize_fast)と(L0)(L1)の素の関数)
    layers.py               # (L1)層の宣言データ(3様式の定義と(closure_probe)の11段の初期値セット)
    _core.cpp               # (L0)(L1)の(C++)本体(拡張の実体)
    closure_probe_adapter.py      # (L2)キャッシュ受け取り・score閉包・プロトコル定数のピン留め
    driver.py               # (L2)(high_optimize_fast)((python)側の提案ループ)
    harness.py              # 黄金検収ハーネス(照合対象と黄金値の組を登録して走らせる)
  tests/                    # 黄金検収テスト(第7節)
  scripts/golden_preflight.py  # 本丸: 予備実測プロトコルの再現比較(ハーネスを使用)
  .github/workflows/ci.yml
  .github/workflows/publish.yml  # (PyPI)公開(タグ(v*)の(push)で発火。決定18)
  MANIFEST.in               # (sdist)の同梱物の追加分(SPEC.md・tests・scripts)
```

- 構成の理由: (L0)(L1)は拡張1ファイル(_core.cpp)に集約する((bit)同一の照合対象を小さく保つ)。層宣言(layers.py)と(C++)本体を分けるのは「データで構成を差し替え、順序は固定」という(L1)の契約をファイルでも示すため。(L2)を(closure_probe_adapter)と(driver)に分けるのは、乱数と制御が(python)に留まるという責任境界をファイルでも示すため。ハーネス(harness.py)は道具として切り出し、(M2)や(measure_full)化の際にも同じ道具を使う。
- (numpy)は依存にしない。キャッシュの受け渡しは(array)モジュールと(bytes)で足りる。
- 環境と進め方: 実装・検収の実行は(1) 実機(devhost、(NixOS)、8コア(Ryzen AI 7 350))または(2) (CI)(GitHub Actions。ubuntu-latest、コンパイラあり)で行う。制作は(vibe CLI)を実機で使って進める(2026-12-04指示)。(bit)同一の実証は(devhost)か(CI)の黄金試験が担う。(devhost)では(venv)内でのローカルビルド(pip install -e .)で足りる。配布は決定18で決まった(第9節)。(sdist)のみで、導入側の機械でビルドする。
- (CI)の割り切り: 通常の(push)ごとのテストは縮小プロトコル(掃引角2・標本5x4・反復50)の黄金試験に限り、予備実測と同じフルプロトコル(反復800)は(workflow_dispatch)の手動実行にする(フルは(python)正本側だけで10分超の見込み)。
- 文言規約: repoの文言検査(kensa)は(python)・(C++)・コメントを区別無く適用する(和文ラテン混入は括弧退避、簡体字・全角英数・emダッシュ禁止。旧名(nichika)で2026-12-04に確立した規約と同じ)。

## 6. タスク列

各タスクは独立してコミットでき、テストが通る状態を保つ(RED→GREEN)。テストの多くは(closure_probe)の正本関数との(bit)突き合わせなので、テスト環境には(closure_probe)の(clone)が必要になる(テストは(import)で使うだけで、変更はしない)。

T1〜T9は旧8段を対象とした2026-12-04〜05の実装記録であり、節内の「8段」と条件数は当時のものとして保持する。2026-12-27のM1-h対応で現行の宣言と試験は11段へ拡張済みで、現行の段の意味論は第4節、検証状況は第8節・第9節が正本である。

### T1 足場と四元数コア((L0))

- 狙い: (repo)足場と、(bit)同一の四元数演算の土台を作る。
- 対象: (pyproject.toml)・(setup.py)・(closure_scorer/_core.cpp)・(closure_scorer/__init__.py)・(tests/test_quat_golden.py)・(ci.yml)。
- 変更: (setuptools)の(C)拡張1本。コンパイル旗は(-O2 -ffp-contract=off)。(qmul)・(qconj)・(qnorm)・(qinv)・(qdist)・(normalize)・(qmean)を正本どおりに実装し、(python)面には(closure_scorer.qmul(a,b))のような素の関数として出す。
- 証明テスト: 乱数4組(種固定)100件で(closure_probe.quat)と(struct.pack)の(byte)列まで完全一致。恒等・零ノルム((ValueError)の昇格)・(-0.0)の素通しを検査。

### T2 ゲージ写像(kappa)の適用((L1))

- 狙い: 8段全部の(kappa)適用を(bit)同一に実装する。
- 対象: (closure_scorer/layers.py)・(closure_scorer/_core.cpp)・(tests/test_kappa_golden.py)。
- 変更: (affine20)・単隠れ・2層の3様式の宣言データ(layers.py)と評価部を実装する((closure_scorer.kappa_eval(spec, params, u))。段名での呼び出しは(closure_probe)の8段の初期値セット経由)。
- 証明テスト: 全8段×{恒等パラメータ、乱数パラメータ}×乱数u 100件で(closure_probe.rungs.make_kappa)と完全一致。恒等パラメータは出力が入力と完全一致((ReLU)対の正確性)。2層段は層の順序(層1→層2)を、(x2)でない段は1層を検査。
- 訂正((T2)実装時・2026-12-04): 恒等パラメータの出力は各層が(normalize)を挟むため、1層段は(normalize(u))、2層段は(normalize(normalize(u)))に一致する(「入力と完全一致」はこの正規化の分だけ厳密には成り立たない)。検査は層の数に合わせ、正本との一致を同時に要求する。

### T3 スコア部品(一貫性・較正比・中央値)((L0)(L1))

- 狙い: スコアの材料を(bit)同一に実装する。
- 対象: (closure_scorer/_core.cpp)・(tests/test_score_parts_golden.py)。
- 変更: (_consistency_of)・(_nontriv_ratio)相当と(中央値)((a+b)/2の意味論)を(内部関数)として実装。
- 証明テスト: (closure_probe.capacity)の2関数と、偶数個・奇数個・同一値を含む中央値で完全一致。較正比の分母(2.0*sin(theta/4.0)+EPS)は掃引角ごとに1回だけ計算して同一bitを再利用できることを検査(値は毎回同一になるため順序の影響を受けない)。

### T4 スコア評価器とキャッシュの取り込み((L2))

- 狙い: 第2節の(GaugeScorer)を完成させる(早期棄却はまだ入れない)。
- 対象: (closure_scorer/_core.cpp)・(closure_scorer/closure_probe_adapter.py)・(closure_scorer/__init__.py)・(tests/test_scorer_golden.py)。
- 変更: キャッシュ(plainな(dict))の取り込みと平坦化、(score(params))(罰項・ガード・(ValueError)の昇格を含む)。実装時点では決定12前の署名(score(params, best=None))で作り、(T5)の採決で(score)と(decide)に分離した。
- 証明テスト: 縮小キャッシュ(掃引角2・標本5x4)で(closure_probe.rungs)の(score)閉包と、乱数提案200件×全8段×(λ)0/0.01/0.1で(score・cons_max・ratio_min)が完全一致。ゼロノルム提案のスキップ意味論も一致。

### T5 早期棄却(案A)((L1)の内部ループ)

- 狙い: 高速化第一弾の意味論を(C++)内部ループへ組み込む。
- 対象: (closure_scorer/_core.cpp)・(tests/test_early_reject.py)。
- 変更: 掃引角1件ごとの打ち切り判定(第4節の2条件)。決定12により、打ち切りは(decide(params, best))の入口に分離し、(score(params))は常に完全な3値を返す。
- 証明テスト: (decide)の受理判定が(score)からの判定と完全一致することを200提案で検査(決定不変の直接実証)。打ち切りが実際に起きる提案(高いスコア)を含め、打ち切った提案の(score)が(best)以上であること、(score)が打ち切らないこと、(decide)の打ち切り回数が観測できることを検査する。

### T6 駆動(high_optimize_fast)((L2))

- 狙い: (rungs.high_optimize)と同じ引数・戻りの駆動を置く(提案ループは(python))。
- 対象: (closure_scorer/driver.py)・(tests/test_driver_golden.py)。
- 変更: 提案乱数((random.Random(seed+1))・歩幅減衰・受理・(HighOpt)相当の戻り。既定は(closure_scorer)内に同等の(dataclass)を置く。
- 証明テスト: 縮小プロトコル(掃引角2・標本5x4・反復50)で全8段×(λ)0/0.1について、(closure_probe.rungs.high_optimize)の(params・accepts・opt_score・penalty)が完全一致(丸め前の生値での一致も別項目で検査)。

### T7 黄金検収ハーネス(道具化+予備実測の再現)

- 狙い: 決定9の黄金検収を1コマンドで回せるようにする。照合対象の関数と黄金値の組を登録して走らせる道具(決定10)として作る。
- 対象: (closure_scorer/harness.py)・(scripts/golden_preflight.py)。
- 変更: ハーネス本体と、(M1-g)予備実測プロトコル(同族歪み(ExactProductSubject)+実アフィン、乱数種123・倍率0.1・漸近段4段・反復800・(λ)0/0.01/0.1)を正本と高速側の両方で走らせ、報告(JSON)を値ごとに差分比較する(ハーネスの最初の顧客設定)。
- 証明テスト(黄金値、正本側で2026-12-04に2回の実測で同一値を確認済み): 恒等(0.125046)、(hidden192=0.06775)(受理23)、(hidden384=0.066451)(受理24)、(hidden96x2=0.083079)(受理9)、(hidden192x2=0.086685)(受理12)、(λ)=1.0は受理0・罰項0。高速側はこれらと完全一致を要求する。

### T8 性能ゲートと(CI)

- 狙い: 高速化の実証と(CI)での常時検査を確立する。
- 対象: (scripts/bench.py)・(ci.yml)。
- 変更: (hidden384)・反復800の1条件で正本と高速の壁時間を計測。フルプロトコルの黄金試験は(workflow_dispatch)へ。
- 証明テスト: 部品スコア評価の壁時間で10倍以上をゲートとする(目標の根拠: スコア評価が部品の84%)。(CI)の縮小プロトコルは緑を持続。

### T9 正本反映

- 狙い: 成果を恒久記録に載せる。実装側の完了報告で止め、知識側の正本反映((KNOWLEDGE.md)更新履歴・計画書の版上げ・論文への付録章)は本人が(Vibe Work)側で行う。
- 対象: 実測値(高速化倍率・黄金一致)の報告と、本書の未決事項(第9節)を採決へ回す材料の整理。

## 7. 検収チェーン(acceptance)

1. 単位黄金(T1〜T5): 全ての部品関数が(closure_probe)正本と(bit)一致。
2. 駆動黄金(T6): 縮小プロトコルで(high_optimize)全体が一致。
3. 本丸黄金(T7): 予備実測の数値が黄金値と完全一致((devhost)で実施)。
4. 実測黄金(T7の延長): (M1-g)本測定の部品(JSON)1個を高速側で再実行し、既存の部品(JSON)と完全一致すること(黄金値が増えるたびに再確認する価値がある)。
5. 性能(T8): 10倍以上。
6. 文言検査(kensa): repoの文言規約(第5節)を通す。
7. (closure_probe)側の凍結ファイルを無断で変更しない。統合済みの縫い目を変える場合は、凍結ブロック1の(SHA-256)更新と等価試験を伴う。

検収の帰属: 1〜3はパッケージ側の責任(決定9)。(closure_probe)の(FREEZE.md)や凍結(SHA-256)を無断で変えない。統合済みの縫い目に関する更新は第8節のとおり、該当ブロックの更新と検収を伴う。クロスプラットフォームの(bit)同一は保証しない(第3節)。黄金試験は実行機械ごとに行う(初回は(devhost)、(CI)は(ubuntu)の縮小プロトコルのみ)。

## 8. closure_probeへの統合(旧名で実装済み、改名枝で移行中)

決定20で旧名(nichika)への採用と統合が確定し、(TASK-SCORER.md)の実装が完了している。実装コミットは(81836bf)、完了報告は(7af3862)。改名枝では同じ縫い目を(closure_probe)/(closure_scorer)へ移し、縮小プロトコルの等価性は(CI)で確認済み。全プロトコルの等価性は未検証。現在の縫い目は次のとおり。

- 縫い目の形: (rungs.high_optimize)のオプション引数(scorer=None)。(None)なら(python)閉包、渡されればその(scorer)へ評価を委ねる。駆動側の(--scorer)は部品(JSON)へ(scoring_path)を記録する。
- 導入の作法: 決定21は旧名(nichika)が旧配布名(nichika-scorer)を前提依存とすることだった(3aa449e)。改名枝では同じ依存関係を(closure_probe)と(closure-scorer)へ移す。(pyproject.toml)に依存を宣言し、(import)は無条件。切り替えは引数のみで、既定は(python)正本。
- 等価試験: 統合時点の(tests/test_scorer_seam.py)は全8段x(λ)0/0.01/0.1の24条件で完全一致を確認した。縫い目を変える場合は、同じ等価性と黄金検収を再確認する。
- 使用実績: (M1-h)本測定では旧8段に(scorer)経路を使った。補間3段は評価器が未対応のため(python)正本で評価し、使用経路は(scoring_path)に記録した。
- M1-h対応(2026-12-27): (scorer)側へ(linear12)・(linear14)・(affine18)を追加し、宣言・恒等初期値・(kappa)・(GaugeScorer)・駆動を正本と照合した。run 52123870621ではPython 3.10/3.12の各70試験を実行し、1件の(skip)を除いて全て成功した。既存の全段試験も11段へ自動で拡張されて成功した。(closure-probe)側の(M1H)の評価経路は(python)のまま維持で、経路変更は別採決とする。通常のPR CIでは全プロトコル比較がskipされるため、全プロトコルの(bit)同一は未検証のまま。
- 凍結との関係: 統合時に凍結ブロック1の(SHA-256)を(rungs.py)と(m1g.py)へ更新済み。以降の変更も、該当する凍結(SHA-256)の更新とテスト追加をセットで行う。

## 9. 採決状況

採決済み:

- 決定10: 層分離構成((L0)代数コア・(L1)ゲージ評価エンジン・(L2)nichikaアダプタ)と黄金検収ハーネスの道具化。汎用化の範囲はハーネスまで(防壁と再利用の当ては第2節)。
- 決定12(2026-12-04・(T5)実装時): (score)と(decide)の分離。公開の(score(params))は常に完全な3値を返し(早期棄却をしない)、黄金検収の照合対象は(best)の有無で条件付けしない。打ち切りは(decide(params, best))に分離し、駆動はそちらを使う。棄却提案の暫定値は駆動の出力に現れず、受理提案は必ず全額計算なので(T6)の意味論に影響しない。打ち切り条件は第4節の2条件を字面どおり(順序も含めて)実装する。
- 決定11: パッケージ名は(nichika-scorer)。責任の住所(nichika正本との黄金検収)と引き受ける機能(スコア評価)を名前が言う。repo名=(nichika-scorer)、import名=(nichika_scorer)、拡張=(nichika_scorer._core)。仮称(kagami)(鏡)、hisame、(sumire)は廃案。(PyPI)名の空きは公開時に確認済み。
- 決定18(2026-12-05): (pip)配布の採決。(PyPI)へ公開する。配布名(nichika-scorer)、版は(0.1.0)から、配布物は(sdist)のみ(未決1・2を解決)。(bit)同一が機械毎であるため、(wheel)の事前ビルドはしない。導入側の機械でビルドして黄金試験を走らせる。(README)に機械差の注意を明記する。公開経路は(publish.yml)(タグ(v*)の(push)で発火し、(sdist)のビルド、配布物からの黄金試験、(twine check)、(Trusted Publishing)を1本で回す)。初回は(PyPI)側の(pending publisher)登録(owner=(sh-sunfaded)、repo=(nichika-scorer)、workflow=(publish.yml)、environment=(pypi))と配布名の空き確認は実機で実施済み。採決番号の決定13〜17は親プロジェクト側の採決で、本repoの対象外である。
- 決定19(2026-12-05): (golden_preflight.py)の(sys.path)操作の採決。本(repo)の根の挿入を先頭(insert(0))から末尾(append)へ変え、(pip)導入済みの(nichika_scorer)を本(repo)根の未ビルドパッケージが覆い隠すのを防ぐ((publish)の(sdist)検収でpublish #2が落ちた原因)。正本(nichika)側の挿入は先頭のまま不変。未導入・編集可能導入では挙動は変わらない。
- 決定20(2026-12-05): (nichika)への採用と統合を確定。縫目は(scorer=None)、切り替えは引数のみ、既定は(python)正本。実装(81836bf)と完了報告(7af3862)は済み。
- 統合状況: 等価試験は全8段x(λ)3の24条件で完全一致。(M1-g)部品の再実行も値が全キー一致。(M1-h)では旧8段に(scorer)経路を使い、補間3段は(python)正本。
- 決定21(2026-12-05): (nichika)は(nichika-scorer)を前提依存とする(3aa449e)。任意導入から無条件(import)・依存宣言へ変え、純標準ライブラリだけでの(clone)即実行保証は破棄。(python)正本と既定の評価経路は不変。
- 制作実績: (vibe CLI)を実機で使い、(T1)〜(T9)を完了(2026-12-04〜05)。

- 改名(2026-12-27、本人採決): repo名を(closure-probe)/(closure-scorer)へ変更し、配布名=(closure-probe)/(closure-scorer)、(import)名=(closure_probe)/(closure_scorer)、(CLI)=(closure-probe)、環境変数=(CLOSURE_PROBE_PATH)/(CLOSURE_PROBE_REV)/(CLOSURE_SCORER_FULL)、アダプタ=(closure_probe_adapter.py)へ統一する。互換shimは作らない。測定値・乱数種・区間・凍結結果・日付付き履歴は保持し、現行の運用名だけを移行する。
- M1-h対応(2026-12-27、本人採決): (scorer)へ(linear12)・(linear14)・(affine18)を追加する。(affine20)の恒等尾部を補う位置はC++の(gauge_build)とし、Python側だけの補完で高段APIを未対応のまま残さない。提案・罰項は元の12/14/18項のまま扱い、(kappa)の演算順序と既存8段の数値意味論は変えない。(closure-probe)側の(M1H)経路変更は本採決に含めない。
- 改名後の検証状況: run 52123870621でC++ビルド・拡張(import)・Python 3.10/3.12の縮小プロトコル70試験を実行し、1件の(skip)を除いて全て成功した。補間3段を含む11段の(bit)同一を確認した。文言検査と性能ゲートも成功。全プロトコル比較を担う(full)jobはskipされ、新配布名の(PyPI)公開も未実施。probe側の(CI)は新配布名が公開されるまで依存取得で止まる見込みで、一時的な回避策は入れない。

未決(採決待ち):

1. 提案乱数ループの将来的な(C++)移設: 現計画では(python)に留める(第2節)が、さらに速度が要る場合の次の一手として棚上げる。移設する場合は(CPython)の(random)意味論の正本化が前提。
2. 測定本体(measure_full)の(C++)化: 第一スコープ外(第1節)だが、測定回数が増えるなら同じ手法で移せる。契約は本書のまま使える。
3. 案E((numpy)化)の再審議の要否: 決定20で高速化の主力が(C++)に定まったため、必要かだけを改めて採決する。

## 10. 引き継ぎメモ

- 読むもの(この順で): (1) 本書、(2) (closure_probe)のrepo(クローンして(FREEZE.md)ブロック1〜6と(closure_probe/rungs.py)・(quat.py)・(capacity.py)・(measure.py)を開く)。設計判断の経緯の正本は(npu-paradigm)知識側にあるが、実装に必要な材料は本書と(closure_probe)repoで足りる。
- (repo)の状態: 改名枝の相互検証では(ci.yml)と(publish.yml)の(CLOSURE_PROBE_REV)をprobe改名枝の(b0b998a4708b4758a1061dcbd300d232919154ac)へ固定した。mainへマージする前には、それぞれのmainのコミットへ再固定する。旧公開版は(nichika-scorer)0.1.0で、新配布名(closure-scorer)は未公開。
- 黄金値は(T7)に埋めたものが正本。(M1-g)や(M1-h)の実測部品は追加の照合材料であり、(T7)の黄金値を置き換えるものではない。
- 実行環境: 実装・検収は実機(devhost)または(CI)。変更時は関連する黄金試験と文言検査を走らせ、コミット毎にテストが通る状態を保つ。実機の手順は本repoの(README)に置く。
- この仕様書自体の更新規則: 採決が済むごとに第9節の該当項目を決定へ書き換え、版番号を上げる(現在(v0.9))。実装中に第4節の仕様と(closure_probe)のrepoの正本が食い違った場合は(closure_probe)が常に正本であり、本書を訂正する。

## 更新履歴

- 2026-12-27 (v0.9): 本人の採決を受けてM1-hの補間3段を(scorer)へ追加し、現行を11段へ更新した。C++の(gauge_build)が12/14/18/20項を受け、(affine20)の恒等尾部を補う。run 52123870621でPython 3.10/3.12の各70試験を実行して1件の(skip)を除き全て成功し、文言検査と性能ゲートも成功した。縮小プロトコルの(bit)同一を確認した。全プロトコル比較と新配布名の公開は未実施で、日付付きの旧8段の決定・実装記録・測定結果は変更しない。

- 2026-12-27 (v0.8): 本人の採決を受けてrepo名・配布名・(import)名・(CLI)名・環境変数・アダプタ名を(closure-probe)/(closure-scorer)系へ統一した。互換shimは作らず、日付付きの決定と更新履歴は旧名のまま保持する。測定値・乱数種・区間・黄金値・(bit)同一契約・package版(0.1.0)は不変。新配布名の(PyPI)公開とタグpushは未実施で、改名後のC++ビルドと全結果の(bit)同一は未検証。

- 2026-12-27 (v0.7): 2026-12-05の決定20・21と統合実績をrepoの正本へ同期した。(nichika)への統合は(81836bf)で実装済みで、決定21により前提依存へ移行した(3aa449e)。(M1-h)では旧8段が(scorer)経路、補間3段は(python)正本。第0・1・4・5・7・8・9・10節の現状記述を更新し、(repo)の公開状況の旧記載を削除。数値の中身・黄金値・(bit)同一契約・公開版(0.1.0)は不変。

- 2026-12-05 (v0.6): 決定19((golden_preflight.py)の(sys.path)根挿入を末尾へ)を反映した。publish #2の(sdist)検収落ち(未ビルドの(repo)根パッケージが導入済みパッケージを覆い隠した(import)失敗)を、(sys.path)の挿入位置で防ぐ。正本(nichika)側の挿入は不変。数値の中身・黄金値・(bit)同一契約は(v0.5)から不変。

- 2026-12-05 (v0.5): (pip)配布の採決(決定18: (PyPI)公開、版(0.1.0)から、配布物は(sdist)のみ)を反映。第5節のrepo構成に(publish.yml)と(MANIFEST.in)を追加し、第5節の配布の文言を採決済みへ繋ぎ直した。第9節の未決1・2を決定18へ解決し、残りの未決を番号し直した(第1節の「第9節の5」の参照は「第9節の3」へ直した)。数値の中身・黄金値・(bit)同一契約は(v0.4)から不変。
- 2026-12-04 (v0.4・誤り訂正): 第6節(T6)の駆動が持つ(rand_pure_unit)((action)モードの標本生成)が、正本の左結合の式を補償和で写していた誤りを正本どおりへ戻した(2026-12-04の独立検収で検出。(CPython)3.12.14の実測で20万件中19234件に最下位bit差)。第3節の訂正に挙げた(quat.qnorm)・(quat.qinv)・(rungs.identity_distance)の和は正本も組み込みの(sum)なので変更しない。影響は(action)モードのキャッシュ構築に限られ、(product)モードと(M1-g)の凍結・黄金値は不変。証明テストに(rand_pure_unit)単体の(bit)比較と(action)モードのキャッシュの(byte)比較を追加。版番号は(v0.4)のまま(数値の中身・黄金値・(bit)同一契約は変わらない)。
- 2026-12-04 (v0.4のまま追記): (v0.4)編集時の残差3箇所(冒頭注記の配置の文言、第6節(T4)の旧署名(score(params, best=None))の残存、第10節の版参照が(v0.3)のまま)を訂正し、あわせて第2節API注記内の括弧退避1件を適用した。採決を含まないため版番号は上げない。
- 2026-12-04 (v0.4): (T5)実装時の採決(決定12: (score)と(decide)の分離。(score)は常に完全な3値、(decide)が早期棄却の入口)を反映。第2節のAPIの注記と第6節(T5)の証明テストを書き換え、第9節に決定12を記録。あわせて第3節に(CPython)3.12以降の(sum)の意味論(Neumaierの補償和)の訂正を追記((T1)実装時に検出)。数値の中身・黄金値・(bit)同一契約の他の項目は(v0.3)から不変。
- 2026-12-04 (v0.3): 命名の採決(決定11: パッケージ名=(nichika-scorer)、import名=(nichika_scorer)、拡張=(nichika_scorer._core)、repo名=(nichika-scorer)。仮称(kagami)・hisame・(sumire)は廃案)を反映。全節の仮称を書き換え、第9節の未決1を決定11へ解決。数値の中身・黄金値・(bit)同一契約・層構成は(v0.2)から不変。同日、(v0.3)を本repoの(SPEC.md)として配置(第0・5・9・10節をrepo向けに整え、経緯の恒久記録を(npu-paradigm)知識側へ明け渡した)。
- 2026-12-04 (v0.2): 汎用化の採決(決定10: 層分離((L0)代数コア・(L1)ゲージ評価エンジン・(L2)nichikaアダプタ)と黄金検収ハーネスの道具化)を反映。第2節に層構成を新設し、第5節のパッケージ構成を層構成へ差し替え、第6節のタスクに層タグを付け((T7)をハーネス道具化へ)、第9節を採決状況へ改組。数値の中身・黄金値・(bit)同一契約(第3節)・ホットパスの正本仕様(第4節)は(v0.1)から不変。
- 2026-12-04 (v0.1): 初版(決定7・8・9を受けた計画書として新設)。

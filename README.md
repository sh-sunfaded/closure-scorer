# (nichika-scorer)

## 概要

- 親プロジェクト(nichika)(https://github.com/sh-sunfaded/nichika)の焼きなまし(high_optimize)のうち、スコア評価の部分だけを(C++)に移した(pip)パッケージ。
- (bit)同一契約: 演算順序を1つも変えず、(FMA)の合同を禁じ、(python)正本と最下位の(bit)まで同じ数値を返す。
- 任意利用: (nichika_scorer)があれば速く、なければ(nichika)は現行の(python)正本で動く。(nichika)本体は1行も変えない。
- 層構成: (L0)代数コア(汎用)、(L1)ゲージ評価エンジン(半汎用)、(L2)(nichika)アダプタ(専用)、黄金検収ハーネス(道具)の4部。
- 実装仕様の正本は([SPEC.md](SPEC.md))(採決状況・タスク列(T1〜T9)・黄金検収チェーンまで)。

## 現在の状態

- 仕様は(v0.3)で確定済み(2026-12-04)。実装は(SPEC.md)の(T1)から順に進める。
- (T1)〜(T8)を実装済み(四元数コア・(kappa)適用・スコア部品・スコア評価器・早期棄却・駆動・
  黄金検収ハーネス・性能ゲート)。(T9)(正本反映)は本人の作業。
- 本丸黄金(予備実測の再現)は1コマンドで回る: `python3 scripts/golden_preflight.py`(約7秒)。
  正本側も回して値ごとに比較する場合は `--reference`(数十分)。
- 性能ゲートは `python3 scripts/bench.py`(部品スコア評価の壁時間で10倍以上)。(CI)は縮小条件で
  常時回し、フルプロトコルは(workflow_dispatch)の手動実行にする。
- 実装・検収は実機(devhost)または(CI)で行う((bit)同一の黄金試験は機械毎)。

## 必要環境

- (python)3.10以降と(C++)コンパイラ(g++等)。(CPython)開発ヘッダが要る。
- (numpy)は依存にしない。テストの黄金検収には(nichika)の(clone)が必要。テストは(import)のみで、変更はしない。

## devhost(実機)での手順

(NixOS)の実機で(venv)を作り、ローカルビルドしてテストを走らせる手順。

1. 正本(nichika)を本(repo)の隣に(clone)する(テストの(import)用。以降のタスクで段とキャッシュの照合に使う)。

```
git clone https://github.com/sh-sunfaded/nichika.git ../nichika
git -C ../nichika checkout ff942a1
```

2. (venv)を作り、編集可能モードでビルドする((CPython)開発ヘッダが入った(python)を使う)。

```
python3 -m venv .venv
.venv/bin/pip install -e .
```

3. テストと文言検査を走らせる。テストは正本を(NICHIKA_PATH)で指すか、隣の(clone)を自動で見つける。

```
NICHIKA_PATH=../nichika .venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/kensa.py
```

4. ビルド旗の確認。演算順序の保存のために(-O2 -ffp-contract=off)が必ず付く((FMA)の合同と並べ替えの禁止)。

```
.venv/bin/python setup.py build_ext --inplace 2>&1 | grep -o "\-O[0-9] \-ffp-contract=off"
```

## ライセンス

Apache-2.0([LICENSE](LICENSE)を参照)。

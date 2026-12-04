# (nichika-scorer)

## 概要

- 親プロジェクト(nichika)(https://github.com/sh-sunfaded/nichika)の焼きなまし(high_optimize)のうち、スコア評価の部分だけを(C++)に移した(pip)パッケージ。
- (bit)同一契約: 演算順序を1つも変えず、(FMA)の合同を禁じ、(python)正本と最下位bitまで同じ数値を返す。
- 任意利用: (nichika_scorer)があれば速く、なければ(nichika)は現行の(python)正本で動く。nichika本体は1行も変えない。
- 層構成: (L0)代数コア(汎用)、(L1)ゲージ評価エンジン(半汎用)、(L2)nichikaアダプタ(専用)、黄金検収ハーネス(道具)の4部。
- 実装仕様の正本は([SPEC.md](SPEC.md))(採決状況・タスク列(T1〜T9)・黄金検収チェーンまで)。

## 現在の状態

- 仕様は(v0.3)で確定済み(2026-12-04)。実装は着手前で、(SPEC.md)の(T1)から順に進める。
- 実装・検収は実機(devhost)または(CI)で行う((bit)同一の黄金試験は機械毎)。

## 必要環境

- (python)3と(C++)コンパイラ(g++等)。(CPython)開発ヘッダが要る。必須バージョンは実装(T1)で(pyproject.toml)に確定する。
- (numpy)は依存にしない。テストの黄金検収には(nichika)の(clone)が必要(importのみで、変更はしない)。

## ライセンス

Apache-2.0([LICENSE](LICENSE)を参照)。

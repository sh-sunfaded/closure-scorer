# closure-scorer

`closure-probe` の焼きなまし (`high_optimize`) のうち、スコア評価を `C++` に移したPython拡張です。repo名は `closure-scorer`、`PyPI` の配布名は `nichika-scorer`、`import` 名は `nichika_scorer` です。

## 特徴

- スコア評価だけを `C++` に移し、提案乱数、受理判定、ループは `Python` に残します
- 演算順序を変えず、FMAの合同を禁じたビルドで、同じ機械では正本とビット単位で一致することを検査します
- `GaugeScorer` と `high_optimize_fast` を公開します
- `numpy` には依存しません

> ビット単位の一致は機械ごとに確認するものです。別の`OS`や`CPU`では、同じ数値になることを保証しません。

## 必要なもの

- `Python` 3.10以降
- `C++17` コンパイラーと `CPython` の開発ヘッダー
- 正本との比較試験には `closure-probe` のclone

## インストール

```sh
pip install nichika-scorer
```

配布物は `sdist` だけです。導入する機械で `C++` 拡張をビルドします。

## 使い方

```python
from nichika_scorer import GaugeScorer, high_optimize_fast
```

- `GaugeScorer.score(params)`: 早期棄却せずに完全な評価を返します
- `GaugeScorer.decide(params, best)`: 受理判定に使い、見込みがない提案は早期に打ち切ります
- `high_optimize_fast(...)`: `rungs.high_optimize` と同じ引数と戻り値を持つ高速経路です

引数と戻り値の詳細は [SPEC.md](SPEC.md) を参照してください。

## 開発

```sh
git clone https://github.com/sh-sunfaded/closure-probe.git ../nichika
git -C ../nichika checkout 5788b63b
python3 -m venv .venv
.venv/bin/pip install -e .
NICHIKA_PATH=../nichika .venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/kensa.py
.venv/bin/python scripts/golden_preflight.py
```

## ドキュメント

- [SPEC.md](SPEC.md): 層構成、ビット一致の契約、公開API、検収手順
- [PyPI](https://pypi.org/project/nichika-scorer/): 配布ページ

## ライセンス

[Apache-2.0](LICENSE)

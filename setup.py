"""(bit)同一契約のためのビルド設定。(SPEC)第3節・第5節。

演算順序を保存するスカラ(C++)としてビルドする。(-ffp-contract=off)を必ず明示し、
(FMA)の合同と浮動小数の並べ替えを許す旗(((-ffast-math)・(-Ofast)一式))は使わない。
"""
from setuptools import Extension, setup

FLAGS = [
    "-O2",
    "-ffp-contract=off",
    "-fno-fast-math",
    "-fexcess-precision=standard",
    "-std=c++17",
]

setup(
    ext_modules=[
        Extension(
            "nichika_scorer._core",
            sources=["nichika_scorer/_core.cpp"],
            language="c++",
            extra_compile_args=FLAGS,
        )
    ]
)

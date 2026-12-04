"""テスト補助: 正本(nichika)の(clone)を(import)する。変更はしない((SPEC)第6節)。

探索順は(1) 環境変数(NICHIKA_PATH)、(2) 本(repo)の隣(../nichika)、(3) 二つ上。
見つからない場合は(import)を要するテストだけをスキップする。
"""
import os
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(_HERE)
CANDIDATES = [
    os.environ.get("NICHIKA_PATH", ""),
    os.path.join(REPO_ROOT, "..", "nichika"),
    os.path.join(REPO_ROOT, "..", "..", "nichika"),
]


def find() -> str:
    """正本(nichika)の(clone)の根を返す。無ければ空文字。"""
    for cand in CANDIDATES:
        if not cand:
            continue
        path = os.path.abspath(cand)
        if os.path.isdir(os.path.join(path, "nichika")):
            return path
    return ""


def require() -> str:
    """正本(nichika)を(import)可能にし、根を返す。無ければテストをスキップする。"""
    path = find()
    if not path:
        raise unittest.SkipTest(
            "正本(nichika)の(clone)が見つからない。(NICHIKA_PATH)で指定するか、本(repo)の隣に(clone)する。"
        )
    if path not in sys.path:
        sys.path.insert(0, path)
    import nichika.quat  # noqa: F401  正本が読めることの確認

    return path

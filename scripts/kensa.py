"""文言検査(kensa)。(SPEC)第5節の文言規約を(python)・(C++)・コメントの区別なく適用する。

規約(4種):
- 括弧退避: 和文に接するラテン語は括弧で退避する(例: (python)、(L0))。
- 簡体字: 日本語で使わない簡体字を禁止する。
- 全角英数: 全角の英数字記号(U+FF01..U+FF5E)を禁止する。
- ダッシュ(U+2014): 禁止する。

括弧退避の判定は字面の規則で固定する(担当者の裁量を入れない):

1. 行をラテン語トークン(英数字と _ . / - の連なり)に切り、英字を含むトークンだけを見る。
2. トークンが . / - を含む場合は対象外(ファイル名・点付き識別子・旗は和文ラテン混入と見なさない)。
3. 前後が括弧で退避されていれば適合。
4. 直前または直後が和文(かな・漢字・々)なら違反。和文の句読点が接するだけなら違反としない。

括弧退避の判定から(SPEC.md)だけを外す。(SPEC.md)は知識側の正本の引用であり、
本(repo)が文言を書き換える対象ではないため(簡体字・全角英数・ダッシュの3規約は全ファイルに適用する)。
この規則は(closure_probe)の2026-12-04の文言検査と同じ向き(和文に埋まった語を括弧へ退避する)
であり、字面の判定を再現するものではない。以後の(repo)の正本は本スクリプトの判定とする。

使い方(リポジトリ根から):
    python3 scripts/kensa.py [path ...]

引数が無い場合は(repo)の全対象ファイルを検査する。違反を1件1行で出し、
終了コード1を返す。ファイルは書き換えない(検査のみ)。
"""
import os
import sys

SUFFIXES = {
    ".py",
    ".c",
    ".h",
    ".cpp",
    ".md",
    ".toml",
    ".cfg",
    ".yml",
    ".yaml",
    ".txt",
    ".sh",
}
SKIP_DIRS = {".git", ".venv", "venv", "build", "dist", "__pycache__", ".idea", ".pytest_cache"}
# 括弧退避の判定から外すファイル(知識側の正本の引用)。
MIXED_EXEMPT = {"SPEC.md"}

# 日本語で使わない簡体字。日本語の新字体と字形が重なる字(数・体・国・会・来・図・声・号・
# 化・与・断・写・参など)は入れない。16進のコードポイントで持ち、本ファイル自身が
# 検査に掛からないようにする。
_SIMPLIFIED_HEX = (
    "4e134e1c4e2a4e484e494e504e664e704eec4f184f204f30513f5173534e535553565386"
    "53d1545856fe59045907590d59345b9e5bf95bfc5c815e085e765e945f00636e65e065f6"
    "663e6742678468376d4b7b807ec47ec77ed37edc7edd7edf7ee77eed7f5189c18ba18bba"
    "8bbe8bc18be58bf48d1d8f668f6f8fd08fd9957f95e89875989898ce98de9a6c9c7c9e1f"
    "9f99"
)
SIMPLIFIED = {chr(int(_SIMPLIFIED_HEX[i:i + 4], 16)) for i in range(0, len(_SIMPLIFIED_HEX), 4)}

KANA = ((0x3040, 0x309F), (0x30A0, 0x30FF))
KANJI = ((0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF))
ITERATION = ((0x3005, 0x3005),)
TOKEN_EXTRA = "_./-"


def _is_japanese(ch: str) -> bool:
    if not ch:
        return False
    o = ord(ch)
    return any(lo <= o <= hi for lo, hi in KANA + KANJI + ITERATION)


def _is_token_char(ch: str) -> bool:
    if ch.isascii() and ch.isalnum():
        return True
    return ch.isascii() and ch in TOKEN_EXTRA


def _mixed_violations(line: str) -> list:
    """和文に接するラテン語トークン(括弧退避が無いもの)を検出する。"""
    out = []
    i = 0
    n = len(line)
    while i < n:
        if not _is_token_char(line[i]):
            i += 1
            continue
        start = i
        while start > 0 and _is_token_char(line[start - 1]):
            start -= 1
        end = i
        while end < n and _is_token_char(line[end]):
            end += 1
        token = line[start:end]
        i = end
        if not any(c.isascii() and c.isalpha() for c in token):
            continue
        if any(c in "./-" for c in token):
            continue
        before = line[start - 1] if start > 0 else ""
        after = line[end] if end < n else ""
        if before == "(" and after == ")":
            continue
        if _is_japanese(before) or _is_japanese(after):
            out.append(f"括弧退避: {token}")
    return out


def check_text(text: str, check_mixed: bool = True) -> list:
    """1ファイル分の違反を「行番号: 種別: 内容」の並びで返す。"""
    out = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for ch in line:
            o = ord(ch)
            if 0xFF01 <= o <= 0xFF5E:
                out.append(f"{lineno}: 全角英数: {ch}")
            if ch == "\u2014":
                out.append(f"{lineno}: ダッシュ(U+2014)")
            if ch in SIMPLIFIED:
                out.append(f"{lineno}: 簡体字: {ch}")
        if check_mixed:
            for v in _mixed_violations(line):
                out.append(f"{lineno}: {v}")
    return out


def iter_files(root: str, paths) -> list:
    if paths:
        out = []
        for p in paths:
            if os.path.isdir(p):
                out.extend(iter_files(p, []))
            else:
                out.append(p)
        return out
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in sorted(filenames):
            if os.path.splitext(name)[1] in SUFFIXES:
                found.append(os.path.join(dirpath, name))
    return found


def main(argv) -> int:
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    files = iter_files(root, argv[1:])
    bad = 0
    for path in files:
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except UnicodeDecodeError:
            continue
        exempt = os.path.basename(path) in MIXED_EXEMPT
        violations = check_text(text, check_mixed=not exempt)
        for v in violations:
            print(f"{os.path.relpath(path, root)}: {v}")
        bad += len(violations)
    print(f"検査ファイル数: {len(files)}、違反: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

"""(道具) 黄金検収ハーネス。(SPEC)第2節・第6節(T7)。

「照合対象の関数と黄金値の組」を登録して走らせる道具(決定10)。(closure_probe)が最初の顧客で、
(M2)受理率ベンチと(measure_full)の(C++)化(未決5)が次の顧客。汎用化はこの道具まで。

1件の検査は3つを突き合わせる:
- (target): 照合対象(高速側など)。観察点の写像を返す。
- (reference): 正本(あれば)。観察点の写像を返す。
- (expected): 黄金値(pinned)。観察点の写像。

比較は値ごとの(bit)一致(倍精度は(struct.pack)の(byte)列、整数は符号付き64ビット)。
"""
import json
import struct
from dataclasses import dataclass, field
from typing import Callable, Iterable

# 倍精度の(bit)表現。数値以外は型名つきの字面で比較する。
def bits(value) -> bytes:
    if isinstance(value, bool):
        return b"bool:" + (b"1" if value else b"0")
    if isinstance(value, float):
        return b"f8:" + struct.pack("<d", value)
    if isinstance(value, int):
        return b"i8:" + struct.pack("<q", value)
    return b"repr:" + repr(value).encode("utf-8")


@dataclass(frozen=True)
class Case:
    """照合対象と黄金値の組。"""

    name: str
    target: Callable[[], dict]
    reference: Callable[[], dict] | None = None
    expected: dict | None = None


@dataclass
class CaseResult:
    """1件の検査結果。不一致は値ごとに((key)・種別・観測・相手)で持つ。"""

    name: str
    observed: dict
    reference: dict | None = None
    expected: dict | None = None
    diffs: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.diffs


def _diff(observed: dict, other: dict, label: str, allow_extra: bool = False) -> list:
    """値ごとの(bit)比較。(allow_extra)は(observed)だけにある観察点を許す(黄金値の照合)。"""
    out = []
    for key in sorted(other):
        if key not in observed:
            out.append({"key": key, "kind": f"{label}:missing", "other": other[key]})
        elif bits(observed[key]) != bits(other[key]):
            out.append(
                {"key": key, "kind": f"{label}:value", "observed": observed[key], "other": other[key]}
            )
    if allow_extra:
        return out
    for key in sorted(observed):
        if key not in other:
            out.append({"key": key, "kind": f"{label}:extra", "observed": observed[key]})
    return out


class GoldenHarness:
    """照合対象の関数と黄金値の組を登録して走らせる(登録順に実行する)。"""

    def __init__(self):
        self._cases: list[Case] = []

    def add(self, name: str, target: Callable[[], dict], *, reference: Callable[[], dict] | None = None,
            expected: dict | None = None) -> "GoldenHarness":
        self._cases.append(
            Case(name=name, target=target, reference=reference, expected=dict(expected) if expected else None)
        )
        return self

    def cases(self) -> list:
        return list(self._cases)

    def run(self, only: Iterable[str] | None = None) -> list:
        keep = set(only) if only else None
        results = []
        for case in self._cases:
            if keep is not None and case.name not in keep:
                continue
            observed = case.target()
            reference = case.reference() if case.reference is not None else None
            result = CaseResult(
                name=case.name,
                observed=observed,
                reference=reference,
                expected=case.expected,
            )
            if case.expected is not None:
                result.diffs.extend(_diff(observed, case.expected, "golden", allow_extra=True))
            if reference is not None:
                result.diffs.extend(_diff(observed, reference, "reference"))
            results.append(result)
        return results

    def report(self, results: list) -> dict:
        return {
            "ok": all(r.ok for r in results),
            "cases": [
                {
                    "name": r.name,
                    "ok": r.ok,
                    "observed": r.observed,
                    "reference": r.reference,
                    "expected": r.expected,
                    "diffs": r.diffs,
                }
                for r in results
            ],
        }


def summary(results: list) -> str:
    """人が読む1行要約と内訳。"""
    lines = []
    for r in results:
        state = "ok" if r.ok else "NG"
        detail = "" if r.ok else f" 不一致{len(r.diffs)}件: " + ", ".join(
            f"{d['key']}({d['kind']})" for d in r.diffs[:6]
        )
        lines.append(f"[{state}] {r.name}{detail}")
    passed = sum(1 for r in results if r.ok)
    lines.append(f"検査{len(results)}件、一致{passed}件、不一致{len(results) - passed}件")
    return "\n".join(lines)


def to_json(report: dict) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)

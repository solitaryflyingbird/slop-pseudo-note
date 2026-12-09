#!/usr/bin/env python3
"""점검 — 게임 폴더의 깨진 주소 · 겹친 id · 주인 없는 소속 폴더 · 엑셀 흔적 · 순환을 찾는다.

    python3 도구/점검.py "<게임 폴더>"

깨짐이 하나라도 있으면 끝 코드 1. 탐색기생성.py 도 만들 때 같은 점검을 찍는다.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 주소 as A


def report(g, an, quiet=False):
    """점검 결과를 찍고 (깨짐, 주의, 알림) 수를 돌려준다."""
    P = an["problems"]
    n = {lv: sum(1 for x in P if x["level"] == lv) for lv in ("깨짐", "주의", "알림")}
    F = g["files"]
    kinds = {k: sum(1 for f in F.values() if f["kind"] == k) for k in ("table", "json", "image")}
    print("파일: 표 %d · JSON %d · 그림 %d · 주소 %d" % (kinds["table"], kinds["json"], kinds["image"], len(an["addrs"])))
    print("점검: 깨짐 %d · 주의 %d · 알림 %d · 순환 %d" % (n["깨짐"], n["주의"], n["알림"], len(an["cycles"])))
    if quiet:
        return n
    for lv in ("깨짐", "주의", "알림"):
        xs = [x for x in P if x["level"] == lv]
        if not xs:
            continue
        print("\n── %s ──" % lv)
        for x in xs[:60]:
            at = " (%s#%s.%s)" % tuple(x["at"]) if x["at"] else ""
            print("  " + x["msg"] + at)
        if len(xs) > 60:
            print("  … 그 밖 %d개" % (len(xs) - 60))
    if an["cycles"]:
        print("\n── 순환 (참조라 괜찮아요. 탐색기는 한 단계씩만 펼쳐요) ──")
        for c in an["cycles"]:
            print("  " + " → ".join(x.split("/")[-1] for x in c))
    return n


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    g = A.load(sys.argv[1])
    n = report(g, A.analyze(g))
    sys.exit(1 if n["깨짐"] else 0)


if __name__ == "__main__":
    main()

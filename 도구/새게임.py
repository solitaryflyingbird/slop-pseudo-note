#!/usr/bin/env python3
"""새게임 — 빈 게임 폴더 틀을 만든다. 폴더가 비어 있지 않으면 아무것도 안 한다.

    python3 도구/새게임.py "<게임 폴더>"

    <게임>/상태/    인물 · 장비 · 몬스터 같은 기획 표(CSV)
    <게임>/함수/함수.csv   상태를 바꾸는 규칙(입력 · 읽는 곳 · 바꾸는 곳 · 설명)
    <게임>/자료/    JSON
    <게임>/그림/    그림
    <게임>/열연결.csv     표 · 열 · id 표 — 열 이름이 다른 표의 행 id 일 때(머리만)
CSV 는 UTF-8(BOM) 으로 쓴다 — 엑셀에서 열어도 한글이 안 깨진다.
"""
import csv, os, sys

FN_COLS = ["id", "입력", "읽는 곳", "바꾸는 곳", "설명"]
LINK_COLS = ["표", "열", "id 표"]


def write_csv(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = os.path.abspath(sys.argv[1])
    if os.path.isdir(root) and [x for x in os.listdir(root) if not x.startswith(".")]:
        sys.exit("비어 있지 않은 폴더예요 — 아무것도 안 했어요: %s" % root)
    for d in ("상태", "함수", "자료", "그림"):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    write_csv(os.path.join(root, "함수", "함수.csv"), [FN_COLS])
    write_csv(os.path.join(root, "열연결.csv"), [LINK_COLS])
    print("새 게임: %s" % root)
    print("  상태/ · 함수/함수.csv · 자료/ · 그림/ · 열연결.csv")
    print("표를 넣은 뒤: python3 도구/탐색기생성.py \"%s\"" % root)


if __name__ == "__main__":
    main()

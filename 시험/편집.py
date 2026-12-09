#!/usr/bin/env python3
"""편집 시험 — 열 주소 · 주석.csv · 받기.py · 이름바꾸기.py · 바뀐 칸(기준) 을 임시 게임에서 본다.

    python3 시험/편집.py
"""
import importlib.util, json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "도구"))
import 주소 as A
spec = importlib.util.spec_from_file_location("주소시험", os.path.join(ROOT, "시험/주소.py"))
T0 = importlib.util.module_from_spec(spec); spec.loader.exec_module(T0)

ok = bad = 0
def check(name, cond, detail=""):
    global ok, bad
    if cond: ok += 1
    else: bad += 1; print("✗", name, detail)

run = lambda *a: subprocess.run([sys.executable] + [os.path.join(ROOT, "도구", a[0])] + list(a[1:]), capture_output=True, text=True)
rows = lambda G, p: A.read_raw(os.path.join(G, p))


def main():
    T = tempfile.mkdtemp(prefix="편집시험-")
    try:
        G = os.path.join(T, "가 게임"); T0.make(G)
        # 열 주소
        g = A.load(G)
        r = A.resolve(g, "상태/장비.csv", "*.공격력")
        check("열 주소", r["ok"] and r["kind"] == "col" and r["col"] == "공격력", r)
        check("없는 열 주소", not A.resolve(g, "상태/장비.csv", "*.없음")["ok"])
        # 주석.csv — 자료가 아니고, 가리키는 곳을 점검
        A.write_raw(os.path.join(G, "주석.csv"), [["주소", "글", "날짜"], ["@상태/장비.csv#검01.공격력", "보스전 기준", ""], ["@상태/장비.csv", "무기 표", ""], ["@상태/없는.csv#x", "옛 주석", ""]])
        g = A.load(G)
        check("주석은 자료로 안 싣는다", "주석.csv" not in g["files"])
        check("주석 읽기", g["notes"].get("상태/장비.csv#검01.공격력") == "보스전 기준" and g["notes"].get("상태/장비.csv") == "무기 표", g["notes"])
        msgs = [x["msg"] for x in A.analyze(g)["problems"]]
        check("주석 깨짐은 주의", any("주석이 가리키는 곳이 없어요: @상태/없는.csv#x" in m for m in msgs))
        # rewrite_cell
        f = lambda p, fr: ("상태/무기.csv", fr) if p == "상태/장비.csv" else None
        check("주소 바꿔 쓰기", A.rewrite_cell("@@x @상태/장비.csv#검01. 그리고 @상태/인물.csv", f) == "@@x @상태/무기.csv#검01. 그리고 @상태/인물.csv")
        # 받기
        base = A.file_stamp(os.path.join(G, "상태/장비.csv"))
        st = {"cells": {"검01.공격력": "15", "검01.id": "x", "없음.공격력": "1", "검01.없는열": "1"}, "add": [{"id": "활04", "이름": "사냥꾼의 활", "공격력": "9"}, {"id": "검01"}], "del": ["a.b"],
              "notes": {"상태/장비.csv#검01.공격력": "보스전 기준(수정)", "상태/장비.csv": "", "상태/장비.csv#*.공격력": "모든 무기 공통"}, "memos": {"상태/장비.csv#활04": "활 계열 하나 더 만들어 줘"}}
        docs = [{"_id": "d1", "game": "가 게임", "path": "상태/장비.csv", "base": base, "sent": True, "cmd": "메모대로", "state": json.dumps(st, ensure_ascii=False)},
                {"_id": "d2", "game": "가 게임", "path": "상태/인물.csv", "base": "옛판본", "sent": True, "state": json.dumps({"cells": {"에린.이름": "바뀌면 안 됨"}})},
                {"_id": "d3", "game": "가 게임", "path": "", "base": "", "sent": True, "state": json.dumps({"memos": {"": "상점 표 만들어 줘"}})},
                {"_id": "d4", "game": "가 게임", "path": "상태/몬스터.csv", "sent": False, "state": json.dumps({"memos": {"상태/몬스터.csv": "안 보낸 것"}})},
                {"_id": "d5", "game": "다른 게임", "path": "상태/장비.csv", "sent": True, "state": "{}"}]
        os.makedirs(os.path.join(T, "db/edits"))
        for d in docs:
            json.dump({"data": {k: v for k, v in d.items() if k != "_id"}}, open(os.path.join(T, "db/edits", d["_id"] + ".json"), "w"), ensure_ascii=False)
        r = run("받기.py", G, os.path.join(T, "db"))
        out = r.stdout
        check("받기 성공", r.returncode == 0, r.stderr[-300:])
        R = rows(G, "상태/장비.csv")
        check("칸 고침", R[1][2] == "15", R)
        check("id 칸 안 고침", R[1][0] == "검01" and "id 칸" in out)
        check("없는 행 · 열 건너뜀", "「없음」 행이 없어요" in out and "「없는열」 열이 없어요" in out)
        check("행 뺌", not any(r and r[0] == "a.b" for r in R))
        check("행 더함", R[-1][:3] == ["활04", "사냥꾼의 활", "9"], R[-1])
        check("겹친 새 행 건너뜀", "「검01」 가 이미 있어요" in out)
        check("BOM 으로 씀", open(os.path.join(G, "상태/장비.csv"), "rb").read().startswith(b"\xef\xbb\xbf"))
        check("판본 다르면 건너뜀", rows(G, "상태/인물.csv")[1][1] == "에린 하트" and "직접 고침 1개를 건너뜀" in out)
        N = {A.note_key(r[0]): r[1] for r in rows(G, "주석.csv")[1:]}
        check("주석 고침 · 더함 · 지움", N.get("상태/장비.csv#검01.공격력") == "보스전 기준(수정)" and N.get("상태/장비.csv#*.공격력") == "모든 무기 공통" and "상태/장비.csv" not in N, N)
        check("메모는 할 일로", "활 계열 하나 더" in out and "상점 표" in out and "안 보낸 것" not in out)
        check("다른 게임 건너뜀", "다른 게임 문서 1개" in out)
        check("처리한 문서 id", json.loads(out.strip().splitlines()[-1]) == ["d1", "d2", "d3"], out.strip().splitlines()[-1])
        bk = [d for d in os.listdir(os.path.join(G, "쓰레기통")) if d.endswith("받기 전")]
        check("백업", bk and os.path.exists(os.path.join(G, "쓰레기통", bk[0], "상태/장비.csv")) and os.path.exists(os.path.join(G, "쓰레기통", bk[0], "주석.csv")), bk)
        # 이름바꾸기 — 행 id (+ 소속 폴더 · 주석)
        r = run("이름바꾸기.py", G, "상태/몬스터.csv#슬라임", "젤리", "--미리보기")
        check("미리보기는 안 씀", r.returncode == 0 and os.path.isdir(os.path.join(G, "상태/몬스터/슬라임")), r.stdout + r.stderr)
        A.write_raw(os.path.join(G, "주석.csv"), rows(G, "주석.csv") + [["@상태/몬스터/슬라임/드롭.csv#d1", "드롭 주석", ""]])
        r = run("이름바꾸기.py", G, "상태/몬스터.csv#슬라임", "젤리")
        check("행 id 바꾸기", r.returncode == 0 and rows(G, "상태/몬스터.csv")[1][0] == "젤리", r.stdout + r.stderr)
        check("소속 폴더 옮김", os.path.isdir(os.path.join(G, "상태/몬스터/젤리")) and not os.path.exists(os.path.join(G, "상태/몬스터/슬라임")))
        check("가리키던 주소", rows(G, "상태/몬스터.csv")[1][2] == "@상태/몬스터/젤리/드롭.csv")
        check("주석 열쇠도", any(r[0] == "@상태/몬스터/젤리/드롭.csv#d1" for r in rows(G, "주석.csv")))
        r = run("이름바꾸기.py", G, "상태/장비.csv#검01", "검1")
        txt = json.dumps(rows(G, "상태/인물.csv"), ensure_ascii=False) + json.dumps(rows(G, "상태/몬스터/젤리/드롭.csv"), ensure_ascii=False)
        check("행 id 바꾸기 — 칸 주소까지", "@상태/장비.csv#검1\"" in txt and "@상태/장비.csv#검1.공격력" in txt and "#검01" not in txt, txt)
        check("겹치는 새 id 거절", run("이름바꾸기.py", G, "상태/장비.csv#검1", "활04").returncode != 0)
        # 이름바꾸기 — 파일 (+ 딸린 폴더)
        r = run("이름바꾸기.py", G, "상태/몬스터.csv", "상태/괴물.csv")
        check("파일 바꾸기", r.returncode == 0 and os.path.exists(os.path.join(G, "상태/괴물.csv")) and os.path.isdir(os.path.join(G, "상태/괴물/젤리")), r.stdout + r.stderr)
        g = A.load(G)
        o = A.owner_of(g, "상태/괴물/젤리/드롭.csv")
        check("옮긴 뒤 소속", o and o["path"] == "상태/괴물.csv" and o["row"] == "젤리", o)
        check("옮긴 뒤 주소 안 깨짐", not [a for a in A.analyze(g)["addrs"] if not a["ok"] and "괴물" in a["raw"]])
        check("확장자 바꾸기 거절", run("이름바꾸기.py", G, "상태/괴물.csv", "상태/괴물.json").returncode != 0)
        # 기준 · 바뀐 칸
        check("--올렸음", run("탐색기생성.py", G, "--올렸음").returncode == 0 and os.path.exists(os.path.join(G, "탐색기/기준.json")))
        R = rows(G, "상태/장비.csv"); R[1][2] = "99"; R.append(["창05", "창", "7"]); A.write_raw(os.path.join(G, "상태/장비.csv"), R)
        r = run("탐색기생성.py", G)
        html = open(os.path.join(G, "탐색기/index.html"), encoding="utf-8").read()
        D = json.loads(html.split("const D = ", 1)[1].split(";\nconst F =", 1)[0])
        check("바뀐 칸 · 새 행", D["chg"].get("상태/장비.csv") == {"new": False, "rows": ["창05"], "cells": ["검1.공격력"]}, D["chg"])
        check("표 판본 · 주석 실림", D["files"]["상태/장비.csv"]["base"] == A.file_stamp(os.path.join(G, "상태/장비.csv")) and "상태/장비.csv#*.공격력" in D["notes"])
        check("만들기 성공", r.returncode == 0, r.stdout[-300:])
    finally:
        shutil.rmtree(T, ignore_errors=True)
    print("%d 통과 · %d 실패" % (ok, bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

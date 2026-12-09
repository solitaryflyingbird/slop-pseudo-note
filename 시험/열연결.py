#!/usr/bin/env python3
"""열연결 시험 — 열연결.csv(열 이름 = 다른 표의 행 id)의 점검 · 탐색기 자료 · 이름바꾸기 · 새게임.

    python3 시험/열연결.py
"""
import csv, json, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "도구"))
import 주소 as A

ok = bad = 0
def check(name, cond, detail=""):
    global ok, bad
    if cond: ok += 1
    else: bad += 1; print("✗", name, detail)


def w(root, p, rows):
    full = os.path.join(root, p); os.makedirs(os.path.dirname(full) or root, exist_ok=True)
    with open(full, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)


def rd(root, p):
    return list(csv.reader(open(os.path.join(root, p), encoding="utf-8-sig", newline="")))


def make(root):
    w(root, "상태/능력치.csv", [["id", "이름"], ["학력", "학력"], ["체력", "체력"], ["마력", "마력"]])
    w(root, "상태/활동.csv", [["id", "이름", "학력", "체력", "설명"],
                            ["학원", "입시 학원", "+5", "-2", "@상태/활동.csv#휴식.체력 의 반대"],
                            ["휴식", "푹 쉬기", "", "+6", ""]])
    w(root, "주석.csv", [["주소", "글", "날짜"], ["@상태/활동.csv#*.학력", "학력 열 주석", "2026-12-09"]])
    w(root, A.LINKS, [["표", "열", "id 표"], ["@상태/활동.csv", "학력; 체력", "@상태/능력치.csv"]])


def probs(root):
    g = A.load(root); an = A.analyze(g)
    return g, an, [x for x in an["problems"] if A.LINKS in x["msg"]]


def run(*a):
    return subprocess.run([sys.executable, os.path.join(ROOT, "도구", a[0])] + list(a[1:]), capture_output=True, text=True)


def main():
    T = tempfile.mkdtemp(prefix="열연결시험-")
    try:
        G = os.path.join(T, "가 게임"); make(G)

        # 1) 읽기 · 자료 아님
        g, an, P = probs(G)
        check("열연결.csv 는 표로 싣지 않음", A.LINKS not in g["files"])
        check("읽기", g["links"] and g["links"][0]["table"] == "상태/활동.csv" and g["links"][0]["cols"] == ["학력", "체력"], g["links"])
        check("깨끗하면 문제 없음", not P, P)
        check("색인", an["links"] == {"상태/활동.csv": {"학력": ["상태/능력치.csv", True], "체력": ["상태/능력치.csv", True]}}, an["links"])

        # 2) 능력치 행을 지우면 깨짐 (04 의 매력 사례)
        w(G, "상태/능력치.csv", [["id", "이름"], ["학력", "학력"], ["마력", "마력"]])
        _, an, P = probs(G)
        check("id 표 행 없음 → 깨짐", any(x["level"] == "깨짐" and "「체력」 행이 없어요" in x["msg"] for x in P), P)
        check("색인에 행 없음 표시", an["links"]["상태/활동.csv"]["체력"] == ["상태/능력치.csv", False])
        make(G)

        # 3) 활동 열을 지우면 깨짐
        w(G, "상태/활동.csv", [["id", "이름", "체력"], ["휴식", "푹 쉬기", "+6"]])
        _, _, P = probs(G)
        check("표 열 없음 → 깨짐", any(x["level"] == "깨짐" and "「학력」 열이 없어요" in x["msg"] for x in P), P)
        make(G)

        # 4) 없는 표 · 빈 열 · 두 번
        w(G, A.LINKS, [["표", "열", "id 표"], ["@상태/없는.csv", "학력", "@상태/능력치.csv"], ["@상태/활동.csv", "", "@상태/능력치.csv"],
                      ["@상태/활동.csv", "학력; 학력", "@상태/능력치.csv"]])
        _, _, P = probs(G)
        check("없는 표 → 깨짐", any(x["level"] == "깨짐" and "없는.csv" in x["msg"] for x in P), P)
        check("열 안 적음 → 주의", any(x["level"] == "주의" and "열을 적지 않았어요" in x["msg"] for x in P), P)
        check("두 번 → 주의", any(x["level"] == "주의" and "두 번" in x["msg"] for x in P), P)
        make(G)

        # 5) 판본이 열연결에 따라 바뀜
        s1 = A.stamp(A.load(G))
        w(G, A.LINKS, [["표", "열", "id 표"], ["@상태/활동.csv", "학력", "@상태/능력치.csv"]])
        check("판본에 열연결 포함", A.stamp(A.load(G)) != s1)
        make(G)

        # 6) 탐색기 자료
        r = run("탐색기생성.py", G)
        check("탐색기생성", r.returncode == 0, r.stdout + r.stderr)
        html = open(os.path.join(G, "탐색기/index.html"), encoding="utf-8").read()
        m = re.search(r'"links": (\{.*?\}\}),', html)
        check("탐색기에 links", m and json.loads(m.group(1))["상태/활동.csv"]["학력"][0] == "상태/능력치.csv", m and m.group(1))

        # 7) 이름바꾸기 — 행 id 가 열 이름 · 열 주소 · 주석 · 열연결까지
        r = run("이름바꾸기.py", G, "상태/능력치.csv#체력", "기력")
        check("이름바꾸기 성공", r.returncode == 0, r.stdout + r.stderr)
        act = rd(G, "상태/활동.csv")
        check("열 이름 바뀜", act[0] == ["id", "이름", "학력", "기력", "설명"], act[0])
        check("열 주소 바뀜", act[1][4] == "@상태/활동.csv#휴식.기력 의 반대", act[1][4])
        check("열연결 바뀜", rd(G, A.LINKS)[1][1] == "학력; 기력", rd(G, A.LINKS))
        check("능력치 행 바뀜", [x[0] for x in rd(G, "상태/능력치.csv")] == ["id", "학력", "기력", "마력"])
        r = run("이름바꾸기.py", G, "상태/능력치.csv#학력", "공부")
        check("열 주석 열쇠 바뀜", rd(G, "주석.csv")[1][0] == "@상태/활동.csv#*.공부", rd(G, "주석.csv"))
        _, _, P = probs(G)
        check("바꾼 뒤 깨끗", not P, P)
        # 열 이름이 이미 있으면 거절
        w(G, "상태/활동.csv", [["id", "이름", "공부", "기력", "마력"], ["휴식", "푹 쉬기", "", "+6", ""]])
        check("열 이름 겹치면 거절", run("이름바꾸기.py", G, "상태/능력치.csv#기력", "마력").returncode != 0)
        check("열연결 안 걸린 행은 그대로 바꿈", run("이름바꾸기.py", G, "상태/능력치.csv#마력", "마나").returncode == 0 and rd(G, "상태/활동.csv")[0][4] == "마력")

        # 8) 이름바꾸기 — 파일이면 열연결 주소도
        r = run("이름바꾸기.py", G, "상태/능력치.csv", "상태/스탯.csv")
        check("파일 이름 → 열연결 id 표", r.returncode == 0 and rd(G, A.LINKS)[1][2] == "@상태/스탯.csv", rd(G, A.LINKS))
        r = run("이름바꾸기.py", G, "상태/활동.csv", "상태/행동.csv")
        check("파일 이름 → 열연결 표", r.returncode == 0 and rd(G, A.LINKS)[1][0] == "@상태/행동.csv", rd(G, A.LINKS))

        # 9) 새게임이 열연결.csv 머리를 둔다
        N = os.path.join(T, "새 게임")
        run("새게임.py", N)
        check("새게임 열연결.csv", rd(N, A.LINKS) == [["표", "열", "id 표"]])
    finally:
        shutil.rmtree(T, ignore_errors=True)
    print("%d 통과 · %d 실패" % (ok, bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

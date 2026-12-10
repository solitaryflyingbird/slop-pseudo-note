#!/usr/bin/env python3
"""주소 시험 — 임시 게임 폴더를 만들어 주소 풀기 · 소속 · 점검 · 탐색기생성 · 새게임을 본다.

    python3 시험/주소.py                 시험
    python3 시험/주소.py --만들기 <폴더>   시험용 게임만 만든다(누르기.test.js 가 쓴다)
"""
import csv, json, os, shutil, struct, subprocess, sys, tempfile, unicodedata, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "도구"))
import 주소 as A


def png(path, rgb=(200, 120, 40)):
    raw = b"".join(b"\x00" + bytes(rgb) * 4 for _ in range(4))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def make(root):
    def w(p, rows, enc="utf-8-sig"):
        full = os.path.join(root, p); os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding=enc, newline="") as f:
            csv.writer(f).writerows(rows)
    w("상태/인물.csv", [["id", "이름", "장비", "동료", "메모"],
                       ["에린", "에린 하트", "@상태/장비.csv#검01", "@상태/인물.csv#미아", "힘은 @자료/a.json#에린.힘 이다."],
                       ["미아", "미아 로웰", "@상태/장비.csv#없는것", "@상태/인물.csv#에린", "(@그림/에린.png) 와 닮음, @@표시"]])
    w("상태/장비.csv", [["id", "이름", "공격력"], ["검01", "견습 검", "12"], ["검01", "겹친 검", "1"], ["1.5E+03", "지수", "0"], ["a.b", "점", "0"]])
    w("상태/몬스터.csv", [["id", "이름", "드롭"], ["슬라임", "푸른 슬라임", "@상태/몬스터/슬라임/드롭.csv"]])
    w("상태/몬스터/슬라임/드롭.csv", [["id", "아이템"], ["d1", "@상태/장비.csv#검01.공격력"], ["d2", "@상태/장비.csv#검01.없는열"]])
    w("상태/몬스터/유령/x.csv", [["id"], ["1"]])
    w("상태/몬스터/설명.csv", [["id", "글"], ["s1", "@그림/에린.png#x"]])
    w("상태/옛표.csv", [["id", "이름"], ["가", "나"]], enc="cp949")
    w("상태/넘침.csv", [["id", "이름"], ["가", "나", "넘친 칸"]])
    w(unicodedata.normalize("NFD", "상태/한글.csv"), [["id"], ["가"]])
    w("함수/함수.csv", [["id", "바꾸는 곳"], ["f1", "@상태/인물.csv#{인물}.장비"], ["f2", "@상태/몬스터/슬라임/드롭.csv; @상태/한글.csv#가; @자료/a.json#목록.1; @메모.txt"]])
    os.makedirs(os.path.join(root, "자료"), exist_ok=True)
    json.dump({"에린": {"힘": 3}, "목록": [1, 2]}, open(os.path.join(root, "자료/a.json"), "w"), ensure_ascii=False)
    json.dump({"x": 1}, open(os.path.join(root, "자료/안씀.json"), "w"))
    open(os.path.join(root, "자료/깨진.json"), "w").write("{nope")
    os.makedirs(os.path.join(root, "그림"), exist_ok=True)
    png(os.path.join(root, "그림/에린.png"))
    open(os.path.join(root, "메모.txt"), "w").write("메모")
    os.makedirs(os.path.join(root, "쓰레기통"), exist_ok=True)
    w("쓰레기통/버린.csv", [["id"], ["x"]])
    w("딴저장소/표.csv", [["id"], ["x"]])                       # 안에 .git 이 든 폴더 — 싣지 않는다
    os.makedirs(os.path.join(root, "딴저장소", ".git"), exist_ok=True)


ok = bad = 0
def check(name, cond, detail=""):
    global ok, bad
    if cond: ok += 1
    else: bad += 1; print("✗", name, detail)


def main():
    if sys.argv[1:2] == ["--만들기"]:
        make(sys.argv[2]); return
    T = tempfile.mkdtemp(prefix="주소시험-")
    try:
        G = os.path.join(T, "가 게임"); make(G)
        # 칸 풀기
        t = A.parse_cell("힘은 @자료/a.json#에린.힘 이다.")
        check("글 속 주소", [x if isinstance(x, str) else x["raw"] for x in t] == ["힘은 ", "@자료/a.json#에린.힘", " 이다."], t)
        t = A.parse_cell("@상태/장비.csv#검01.")
        check("문장 끝 마침표 떼기", t[0]["frag"] == "검01" and t[0]["raw"] == "@상태/장비.csv#검01" and t[1] == ".", t)
        t = A.parse_cell("(@그림/에린.png) 와 닮음, @@표시")
        check("괄호 · @@", t[1]["path"] == "그림/에린.png" and "@표시" in "".join(x for x in t if isinstance(x, str)), t)
        t = A.parse_cell("@a.csv#x; @b.csv")
        check("; 로 둘", [x["path"] for x in t if isinstance(x, dict)] == ["a.csv", "b.csv"], t)
        check("주소 없는 칸", A.parse_cell("그냥 글") == ["그냥 글"])
        # 불러오기
        g = A.load(G)
        F = g["files"]
        check("쓰레기통 · 탐색기는 안 싣는다", not any(p.startswith("쓰레기통") for p in F))
        check("딴 저장소(.git 든 폴더)는 안 싣는다", not any(p.startswith("딴저장소") for p in list(F) + g["other"]))
        check("NFD 파일 이름 → NFC", "상태/한글.csv" in F, list(F))
        check("txt 는 other", "메모.txt" in g["other"])
        check("cp949 읽기", F["상태/옛표.csv"]["enc"] == "cp949" and F["상태/옛표.csv"]["rows"][0] == ["가", "나"])
        check("깨진 JSON", F["자료/깨진.json"]["data"] is None and F["자료/깨진.json"]["err"])
        # 주소 풀기
        R = lambda p, f="": A.resolve(g, p, f)
        check("표", R("상태/장비.csv")["kind"] == "table")
        r = R("상태/장비.csv", "검01")
        check("행 + 표시 이름(첫 행)", r["ok"] and r["kind"] == "row" and r["label"] == "견습 검" and r["ri"] == 0, r)
        r = R("상태/장비.csv", "검01.공격력")
        check("칸 값", r["kind"] == "cell" and r["value"] == "12" and "공격력 12" in r["label"], r)
        check("없는 행", "행이 없어요" in (R("상태/장비.csv", "없는것")["err"] or ""))
        check("없는 열", "열이 없어요" in (R("상태/장비.csv", "검01.없는열")["err"] or ""))
        check("없는 파일", "파일이 없어요" in (R("상태/없음.csv")["err"] or ""))
        check("싣지 않는 파일", "싣지 않는" in (R("메모.txt")["err"] or ""))
        check("JSON 경로", R("자료/a.json", "에린.힘")["value"] == 3)
        check("JSON 배열 번호", R("자료/a.json", "목록.1")["value"] == 2)
        check("JSON 없는 경로", not R("자료/a.json", "에린.꾀")["ok"])
        check("깨진 JSON 가리킴", "읽지 못했어요" in (R("자료/깨진.json")["err"] or ""))
        check("그림", R("그림/에린.png")["kind"] == "image")
        check("그림에 #", not R("그림/에린.png", "x")["ok"])
        check("자리표시자", R("상태/인물.csv", "{인물}.장비")["ph"])
        r = R("상태/인물.csv", "{활동")
        check("닫히지 않은 자리표시자는 깨짐", not r["ok"] and not r["ph"] and "닫히지" in r["err"], r)
        # 소속
        o = A.owner_of(g, "상태/몬스터/슬라임/드롭.csv")
        check("행 소속", o and o["path"] == "상태/몬스터.csv" and o["row"] == "슬라임", o)
        o = A.owner_of(g, "상태/몬스터/설명.csv")
        check("표 소속", o and o["path"] == "상태/몬스터.csv" and o["row"] is None and not o["orphan"], o)
        o = A.owner_of(g, "상태/몬스터/유령/x.csv")
        check("주인 없는 소속 폴더", o and o["orphan"], o)
        check("소속 없음", A.owner_of(g, "상태/인물.csv") is None)
        # 한 번에 · 점검
        an = A.analyze(g)
        msgs = [x["level"] + " " + x["msg"] for x in an["problems"]]
        has = lambda lv, s: any(m.startswith(lv) and s in m for m in msgs)
        check("깨짐: 없는 행", has("깨짐", "없는것"))
        check("깨짐: 없는 열", has("깨짐", "없는열"))
        check("깨짐: 그림 #", has("깨짐", "그림 주소에는"))
        check("깨짐: 싣지 않는 파일 가리킴", has("깨짐", "@메모.txt"))
        check("깨짐: JSON", has("깨짐", "깨진.json"))
        check("주의: 겹친 id", has("주의", "「검01」 가 겹쳐요"))
        check("주의: 점 id", has("주의", "「a.b」 에 점"))
        check("주의: 엑셀 id", has("주의", "1.5E+03"))
        check("주의: cp949", has("주의", "옛표.csv — UTF-8 이 아니에요"))
        check("주의: 넘친 칸", has("주의", "넘침.csv — 머리보다"))
        check("주의: 주인 없는 소속 폴더", has("주의", "상태/몬스터/유령/"))
        check("알림: 안 가리킨 JSON", has("알림", "안씀.json"))
        check("알림: txt 는 조용히", not has("알림", "메모.txt"))
        check("순환", any(set(c) >= {"상태/인물.csv#에린", "상태/인물.csv#미아"} for c in an["cycles"]), an["cycles"])
        src = [a["src"] for a in an["addrs"] if a["raw"] == "@상태/장비.csv#없는것"]
        check("주소가 놓인 곳", src == [["상태/인물.csv", "미아", "장비"]], src)
        cell = an["cells"]["상태/인물.csv"][0][4]
        check("칸 토막", isinstance(cell, dict) and cell["t"][0] == "힘은 " and isinstance(cell["t"][1], int), cell)
        # 점검.py
        r = subprocess.run([sys.executable, os.path.join(ROOT, "도구/점검.py"), G], capture_output=True, text=True)
        check("점검.py 깨짐이면 1", r.returncode == 1 and "깨짐" in r.stdout, r.stdout[-300:])
        # 탐색기생성
        r = subprocess.run([sys.executable, os.path.join(ROOT, "도구/탐색기생성.py"), G], capture_output=True, text=True)
        check("탐색기생성 성공", r.returncode == 0, r.stdout[-400:] + r.stderr[-400:])
        out = os.path.join(G, "탐색기")
        html = open(os.path.join(out, "index.html"), encoding="utf-8").read()
        files = json.load(open(os.path.join(out, "files.json")))
        check("그림 사본 + 목록", len(files) == 1 and os.path.exists(os.path.join(out, files[0])), files)
        check("제목 · 자료 채움", "가 게임 탐색기" in html and "/*%DATA%*/" not in html and "%TITLE%" not in html)
        js = html.split("const D = ", 1)[1].split(";\nconst F =", 1)[0]
        D = json.loads(js)
        check("자료 형식", D["game"] == "가 게임" and D["files"]["상태/몬스터/슬라임/드롭.csv"]["own"] == {"p": "상태/몬스터.csv", "r": "슬라임"}, D["files"].get("상태/몬스터/슬라임/드롭.csv", {}).get("own"))
        check("</script> 막기", "</script" not in js.lower())
        check("탐색기 폴더는 다시 안 싣는다", not any(p.startswith("탐색기") for p in A.load(G)["files"]))
        r = subprocess.run([sys.executable, os.path.join(ROOT, "도구/탐색기생성.py"), G], capture_output=True, text=True)
        check("두 번 만들어도 됨", r.returncode == 0 and len(json.load(open(os.path.join(out, "files.json")))) == 1)
        # 새게임
        N = os.path.join(T, "새"); r = subprocess.run([sys.executable, os.path.join(ROOT, "도구/새게임.py"), N], capture_output=True, text=True)
        check("새게임", r.returncode == 0 and open(os.path.join(N, "함수/함수.csv"), "rb").read().startswith(b"\xef\xbb\xbf"))
        r = subprocess.run([sys.executable, os.path.join(ROOT, "도구/새게임.py"), G], capture_output=True, text=True)
        check("새게임: 비어 있지 않으면 거절", r.returncode != 0 and os.path.exists(os.path.join(G, "상태/인물.csv")))
    finally:
        shutil.rmtree(T, ignore_errors=True)
    print("%d 통과 · %d 실패" % (ok, bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

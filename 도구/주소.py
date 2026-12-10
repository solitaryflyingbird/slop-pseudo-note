#!/usr/bin/env python3
"""주소 — 게임 폴더를 읽고 칸 속 주소(@…)를 푸는 바닥 동사. 다른 도구는 전부 이걸 쓴다.

주소 (경로는 게임 폴더 기준, 확장자가 # 뒤 해석을 정한다)
    @상태/장비.csv              표 전체
    @상태/장비.csv#검01          id 가 검01 인 행(첫 열이 id)
    @상태/장비.csv#검01.공격력    그 행의 칸
    @자료/능력치.json#에린.힘     JSON 안 값 — 점으로 내려가고, 배열은 번호
    @그림/에린.png              파일
    @상태/장비.csv#*.공격력       열 하나(주석 · 메모 대상)
    @@                          글자 그대로의 @
    {인물}                      자리표시자(함수 표). 풀지 않는다
한 칸에 여럿이면 ; 로 잇는다. 글 속에 섞여도 되고, 주소 뒤에는 띄어 쓴다.

소속 — 파일이 놓인 폴더로 정한다. 부모는 늘 하나다.
    몬스터/슬라임/드롭.csv → 몬스터.csv 의 「슬라임」 행
    몬스터/설명.csv        → 몬스터.csv
몬스터.csv 옆 몬스터/ 폴더의 하위 폴더 이름은 행 id 여야 한다. 아니면 점검이 「주인 없는 소속 폴더」로 잡는다.
참조(주소)는 몇 곳에서 가리켜도 된다 — 소속과 상관없다.
"""
import csv, hashlib, io, json, os, re, sys, unicodedata

sys.setrecursionlimit(20000)   # 순환 찾기(깊이 우선)가 긴 참조 사슬에서도 돌게

RESERVED = {"탐색기", "쓰레기통", "판본"}
NOTES = "주석.csv"          # 게임 폴더 맨 위. 주소 · 글 — 칸 · 행 · 열 · 표에 남는 주석(기획 의도 · 설명)
LINKS = "열연결.csv"        # 게임 폴더 맨 위. 표 · 열 · id 표 — 「이 표의 이 열들은 저 표의 행 id 다」
IMG = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
_STOP = r"\s;,()<>\"'「」『』"
ADDR = re.compile(r"@@|@([^%s#]+)(?:#([^%s]+))?" % (_STOP, _STOP))
LABEL_COLS = ("이름", "name", "Name", "NAME")


def nfc(s):
    return unicodedata.normalize("NFC", s)


# ── 읽기 ─────────────────────────────────────────────

def read_csv(full):
    raw = open(full, "rb").read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    try:
        text, enc = raw.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        text, enc = raw.decode("cp949", errors="replace"), "cp949"
    rows = [r for r in csv.reader(io.StringIO(text)) if any(c.strip() for c in r)]
    if not rows:
        return {"kind": "table", "cols": ["id"], "rows": [], "enc": enc, "bom": bom, "extra": 0}
    cols = [nfc(c.strip()) for c in rows[0]]
    n = len(cols)
    extra = sum(1 for r in rows[1:] if len(r) > n and any(c.strip() for c in r[n:]))
    body = [[nfc(c.strip()) for c in (r + [""] * n)[:n]] for r in rows[1:]]
    return {"kind": "table", "cols": cols, "rows": body, "enc": enc, "bom": bom, "extra": extra}


def read_json(full):
    try:
        return {"kind": "json", "data": json.load(open(full, encoding="utf-8-sig")), "err": None}
    except (ValueError, UnicodeDecodeError) as e:
        return {"kind": "json", "data": None, "err": str(e).split("\n")[0]}


def load(root):
    """게임 폴더 → {root, files: {경로: 파일}, other: [실리지 않는 파일]}. 경로는 NFC · / 구분."""
    root = os.path.abspath(root)
    if not os.path.isdir(root):
        raise SystemExit("게임 폴더가 없어요: %s" % root)
    files, other = {}, []
    for dp, dns, fns in os.walk(root):
        # 안에 .git 이 든 폴더는 딴 저장소(예: 게임 폴더에 받아 둔 슬롭라이터)라 게임 자료가 아니다 (2026-12-10)
        dns[:] = sorted(d for d in dns if nfc(d) not in RESERVED and not d.startswith(".")
                        and not os.path.exists(os.path.join(dp, d, ".git")))
        rel = os.path.relpath(dp, root)
        rel = "" if rel == "." else nfc(rel.replace(os.sep, "/"))
        for fn in sorted(fns, key=nfc):
            if fn.startswith("."):
                continue
            p = (rel + "/" if rel else "") + nfc(fn)
            full, ext = os.path.join(dp, fn), os.path.splitext(fn)[1].lower()
            if p in (NOTES, LINKS):
                continue                               # 주석 · 열연결은 자료가 아니다 — 따로 읽는다
            if ext == ".csv":
                files[p] = read_csv(full)
            elif ext == ".json":
                files[p] = read_json(full)
            elif ext in IMG:
                files[p] = {"kind": "image"}
            else:
                other.append(p)
                continue
            files[p]["full"] = full
    return {"root": root, "files": dict(sorted(files.items())), "other": other, "notes": read_notes(root), "links": read_links(root)}


def read_notes(root):
    """주석.csv → {대상 열쇠: 글}. 열쇠는 주소에서 @ 를 뗀 것(경로#조각). 첫 열 주소, 둘째 열 글."""
    full = os.path.join(root, NOTES)
    if not os.path.exists(full):
        return {}
    out = {}
    for r in read_raw(full)[1:]:
        if r and r[0].strip().startswith("@") and len(r) > 1 and r[1].strip():
            out[note_key(r[0].strip())] = r[1].strip()
    return out


def read_links(root):
    """열연결.csv → [{line, table, cols, id}]. 첫 열 표 주소, 둘째 열 열 이름들(; 로 잇기), 셋째 열 id 표 주소.
    예: @상태/활동.csv , 돈; 학력; 체력 , @상태/능력치.csv — 활동.csv 의 그 열 이름들은 능력치.csv 의 행 id 다."""
    full = os.path.join(root, LINKS)
    if not os.path.exists(full):
        return []
    out = []
    for n, r in enumerate(read_raw(full)[1:], 2):
        if not r or not any(c.strip() for c in r):
            continue
        r = (r + ["", "", ""])[:3]
        out.append({"line": n, "table": note_key(r[0]), "id": note_key(r[2]),
                    "cols": [nfc(c.strip()) for c in r[1].split(";") if c.strip()]})
    return out


def col_links(g):
    """열연결 → ({표: {열: [id 표, 행이 있나]}}, 문제 목록). 표 · 열이 실제로 있는 것만 색인에 넣는다."""
    F, idx, out = g["files"], {}, []
    add = lambda lv, msg: out.append({"level": lv, "msg": "%s — %s" % (LINKS, msg), "at": None})
    for L in g.get("links", []):
        t, i, where = L["table"], L["id"], "%d행" % L["line"]
        bad = False
        for p, what in ((t, "표"), (i, "id 표")):
            if not p or p not in F or F[p]["kind"] != "table":
                add("깨짐", "%s: %s 「%s」 가 없어요(표 주소를 @경로.csv 로 적어요)" % (where, what, p)); bad = True
        if not L["cols"]:
            add("주의", "%s: 열을 적지 않았어요" % where)
        if bad:
            continue
        ids = {r[0] for r in F[i]["rows"] if r}
        for c in L["cols"]:
            if c not in F[t]["cols"]:
                add("깨짐", "%s: %s 에 「%s」 열이 없어요" % (where, t, c)); continue
            if c in idx.get(t, {}):
                add("주의", "%s: %s 「%s」 열을 두 번 적었어요" % (where, t, c)); continue
            okr = c in ids
            if not okr:
                add("깨짐", "%s: %s 「%s」 열 — %s 에 「%s」 행이 없어요" % (where, t, c, i, c))
            idx.setdefault(t, {})[c] = [i, okr]
    return idx, out


def note_key(addr):
    """「@상태/장비.csv#검01.공격력」 → 「상태/장비.csv#검01.공격력」, 표는 「상태/장비.csv」."""
    a = nfc(addr.strip()).lstrip("@")
    return a[:-1] if a.endswith("#") else a


def file_stamp(full):
    return hashlib.sha1(open(full, "rb").read()).hexdigest()[:8]


def stamp(g):
    h = hashlib.sha1()
    for p, f in g["files"].items():
        h.update(p.encode()); h.update(open(f["full"], "rb").read())
    for name in (NOTES, LINKS):
        nf = os.path.join(g["root"], name)
        if os.path.exists(nf):
            h.update(open(nf, "rb").read())
    return h.hexdigest()[:6]


# ── 원본 그대로 다시 쓰기 (받기 · 이름바꾸기) ───────────
# read_csv 는 보기용이라 칸을 다듬는다. 고쳐 쓸 때는 날 행을 그대로 들고, 바꾼 칸만 바꾼다.

def read_raw(full):
    raw = open(full, "rb").read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp949", errors="replace")
    return [r for r in csv.reader(io.StringIO(text))]


def write_raw(full, rows):
    """UTF-8(BOM) 으로 쓴다. 임시 파일에 쓰고 바꿔 끼운다."""
    tmp = full + ".tmp"
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)
    os.replace(tmp, full)


def backup(root, paths, why):
    """고치기 전에 한 벌 — <게임>/쓰레기통/<시각> <why>/<경로>."""
    import shutil, time
    d = os.path.join(root, "쓰레기통", time.strftime("%Y%m%d-%H%M%S") + " " + why)
    n, base = 2, d
    while os.path.exists(d):                           # 같은 초에 두 번 — 덮지 않는다
        d = "%s (%d)" % (base, n); n += 1
    for p in paths:
        src = os.path.join(root, p)
        if os.path.exists(src):
            dst = os.path.join(d, p); os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.isdir(src):
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dst)
    return d


def rewrite_cell(text, fn):
    """칸 글 속 주소를 fn(path, frag) → (path, frag) | None 으로 바꾼다. 나머지 글자(@@ 포함)는 그대로."""
    out, last, changed = [], 0, False
    for m in ADDR.finditer(text):
        if m.group(0) == "@@":
            continue
        path, frag = nfc(m.group(1)), nfc(m.group(2) or "")
        tail = ""
        if frag:
            while frag.endswith((".", "…")): tail = frag[-1] + tail; frag = frag[:-1]
        else:
            while path.endswith((".", "…")): tail = path[-1] + tail; path = path[:-1]
        r = fn(path, frag)
        if r and r != (path, frag):
            out.append(text[last:m.start()]); out.append("@" + r[0] + ("#" + r[1] if r[1] else "") + tail)
            last, changed = m.end(), True
    if not changed:
        return text
    out.append(text[last:])
    return "".join(out)


# ── 표 ──────────────────────────────────────────────

def label_col(f):
    for c in LABEL_COLS:
        if c in f["cols"]:
            return f["cols"].index(c)
    return 1 if len(f["cols"]) > 1 else 0


def find_row(f, rid):
    for i, r in enumerate(f["rows"]):
        if r and r[0] == rid:
            return i
    return -1


# ── 주소 ─────────────────────────────────────────────

def parse_cell(text):
    """칸 글 → [글자 | {raw, path, frag}]. 주소가 없으면 [text]."""
    out, last = [], 0
    for m in ADDR.finditer(text):
        if m.start() > last:
            out.append(text[last:m.start()])
        last = m.end()
        if m.group(0) == "@@":
            out.append("@")
            continue
        path, frag, raw = m.group(1), m.group(2) or "", m.group(0)
        tail = ""
        if frag:                                       # 문장 끝 마침표는 주소가 아니다
            while frag.endswith((".", "…")):
                tail = frag[-1] + tail; frag = frag[:-1]
        else:
            while path.endswith((".", "…")):
                tail = path[-1] + tail; path = path[:-1]
        raw = raw[:len(raw) - len(tail)] if tail else raw
        out.append({"raw": raw, "path": nfc(path), "frag": nfc(frag)})
        if tail:
            out.append(tail)
    if last < len(text):
        out.append(text[last:])
    return [t for t in out if t != ""] or [text]


def resolve(g, path, frag):
    """주소 하나를 푼다 → {ok, err, ph, kind, path, row, ri, col, label, value}."""
    r = {"ok": False, "err": None, "ph": False, "kind": None, "path": path, "row": None, "ri": -1, "col": None, "label": "", "value": None}
    if re.search(r"[{}]", path + frag):
        if re.search(r"[{}]", re.sub(r"\{[^{}\s]+\}", "", path + "#" + frag)):
            r["err"] = "자리표시자가 닫히지 않았어요 — { } 안에 빈칸 없이 써요(예: {활동_또는_알바})"
            return r
        r.update(ph=True, ok=True, kind="ph")
        return r
    F = g["files"]
    if path not in F:
        r["err"] = ("싣지 않는 파일이에요: " if path in g["other"] else "파일이 없어요: ") + path
        return r
    f = F[path]
    if f["kind"] == "image":
        if frag:
            r["err"] = "그림 주소에는 # 를 붙이지 않아요"
            return r
        r.update(ok=True, kind="image")
        return r
    if f["kind"] == "json":
        if f["data"] is None:
            r["err"] = "JSON 을 읽지 못했어요: " + path
            return r
        v = f["data"]
        for k in (frag.split(".") if frag else []):
            if isinstance(v, dict) and k in v:
                v = v[k]
            elif isinstance(v, list) and k.isdigit() and int(k) < len(v):
                v = v[int(k)]
            else:
                r["err"] = "%s 안에 「%s」 경로가 없어요" % (path, frag)
                return r
        r.update(ok=True, kind="json", value=v)
        return r
    # 표
    if not frag:
        r.update(ok=True, kind="table")
        return r
    rid, _, col = frag.partition(".")
    name = path.split("/")[-1]
    if rid == "*":                                     # 열
        if not col or col not in f["cols"]:
            r["err"] = "%s 에 「%s」 열이 없어요" % (name, col)
            return r
        r.update(ok=True, kind="col", col=col, label="%s 열" % col)
        return r
    ri = find_row(f, rid)
    if ri < 0:
        r["err"] = "%s 에 id 「%s」 행이 없어요" % (name, rid)
        return r
    if col and col not in f["cols"]:
        r["err"] = "%s 에 「%s」 열이 없어요" % (name, col)
        return r
    row = f["rows"][ri]
    lb = row[label_col(f)]
    r.update(ok=True, kind="cell" if col else "row", row=rid, ri=ri, col=col or None, label=lb)
    if col:
        v = row[f["cols"].index(col)]
        r["value"] = v
        r["label"] = "%s · %s %s" % (lb, col, v) if lb and lb != rid else "%s %s" % (col, v)
    return r


# ── 소속 ─────────────────────────────────────────────

def owner_of(g, p):
    """파일의 소속 부모 → {path, row, orphan} | None. row 가 None 이면 표 소속."""
    F = g["files"]
    d = p.split("/")[:-1]
    if len(d) >= 2:
        t = "/".join(d[:-1]) + ".csv"
        if t in F and F[t]["kind"] == "table":
            ok = find_row(F[t], d[-1]) >= 0
            return {"path": t, "row": d[-1] if ok else None, "orphan": not ok, "folder": "/".join(d)}
    if len(d) >= 1:
        t = "/".join(d) + ".csv"
        if t in F and F[t]["kind"] == "table":
            return {"path": t, "row": None, "orphan": False}
    return None


# ── 한 번에 풀기 ─────────────────────────────────────

def analyze(g):
    """표마다 칸을 풀고 주소 목록 · 소속 · 점검 결과를 만든다.
    → {addrs: [...], cells: {표: [[칸 | {t: [글자 | 주소번호]}]]}, owners: {파일: 부모}, problems: [...], cycles: [...]}"""
    F, addrs, cells = g["files"], [], {}
    for p, f in F.items():
        if f["kind"] != "table":
            continue
        out = []
        for row in f["rows"]:
            orow = []
            for ci, c in enumerate(row):
                toks = parse_cell(c)
                if not any(isinstance(t, dict) for t in toks):
                    orow.append(c)
                    continue
                seq = []
                for t in toks:
                    if isinstance(t, str):
                        seq.append(t)
                        continue
                    r = resolve(g, t["path"], t["frag"])
                    r.update(raw=t["raw"], frag=t["frag"], src=[p, row[0], f["cols"][ci]])
                    seq.append(len(addrs))
                    addrs.append(r)
                orow.append({"t": seq})
            out.append(orow)
        cells[p] = out
    owners = {p: owner_of(g, p) for p in F}
    links, lprobs = col_links(g)
    return {"addrs": addrs, "cells": cells, "owners": owners, "problems": problems(g, addrs, owners) + lprobs,
            "cycles": cycles(addrs), "links": links}


EXCEL_ID = re.compile(r"^\d(\.\d+)?E\+\d+$|^\d{4}-\d{2}-\d{2}$|^\d{1,2}월 \d{1,2}일$")


def problems(g, addrs, owners):
    """점검 — 깨짐(고쳐야 함) · 주의(고치는 게 좋음) · 알림(알아만 둠)."""
    F, out = g["files"], []
    add = lambda lv, msg, at=None: out.append({"level": lv, "msg": msg, "at": at})
    for a in addrs:
        if not a["ok"]:
            add("깨짐", "%s — %s" % (a["raw"], a["err"]), a["src"])
    for p, f in F.items():
        if f["kind"] == "json" and f["err"]:
            add("깨짐", "%s — JSON 을 읽지 못했어요: %s" % (p, f["err"]))
        if f["kind"] != "table":
            continue
        if len(set(f["cols"])) != len(f["cols"]):
            add("주의", "%s — 머리에 같은 열 이름이 있어요" % p)
        if f["enc"] != "utf-8":
            add("주의", "%s — UTF-8 이 아니에요(엑셀이 저장한 듯). UTF-8(BOM) 으로 다시 저장해요" % p)
        if f["extra"]:
            add("주의", "%s — 머리보다 칸이 많은 행이 %d개 있어요(넘친 칸은 안 보여요)" % (p, f["extra"]))
        seen = {}
        for r in f["rows"]:
            rid = r[0]
            if not rid:
                add("주의", "%s — id 가 빈 행이 있어요" % p)
            elif rid in seen:
                add("주의", "%s — id 「%s」 가 겹쳐요(주소는 첫 행으로 가요)" % (p, rid), [p, rid, f["cols"][0]])
            elif "." in rid:
                add("주의", "%s — id 「%s」 에 점이 있어요(칸 주소와 헷갈려요)" % (p, rid), [p, rid, f["cols"][0]])
            elif EXCEL_ID.match(rid):
                add("주의", "%s — id 「%s」 가 엑셀이 바꾼 꼴 같아요(날짜 · 지수)" % (p, rid), [p, rid, f["cols"][0]])
            seen[rid] = 1
            if any("�" in c for c in r):
                add("주의", "%s — 「%s」 행에 깨진 글자(�)가 있어요" % (p, rid), [p, rid, f["cols"][0]])
    gone = set()
    for p, o in owners.items():
        if o and o["orphan"] and o["folder"] not in gone:
            gone.add(o["folder"])
            add("주의", "주인 없는 소속 폴더: %s/ — %s 에 「%s」 행이 없어요" % (o["folder"], o["path"].split("/")[-1], o["folder"].split("/")[-1]))
    pointed = {a["path"] for a in addrs if a["ok"] or a["ph"]}
    for p, f in F.items():
        if f["kind"] in ("image", "json") and p not in pointed and not owners.get(p):
            add("알림", "%s — 아무도 가리키지 않아요" % p)
    for k in g.get("notes", {}):
        path, _, frag = k.partition("#")
        r = resolve(g, path, frag)
        if not r["ok"]:
            add("주의", "주석이 가리키는 곳이 없어요: @%s — %s" % (k, r["err"]))
    for p in g["other"]:
        if p.lower().endswith((".md", ".txt")):
            continue                                   # 메모 · 「탐색기 주소.txt」 는 조용히 둔다
        add("알림", "%s — 싣지 않는 파일이에요(csv · json · 그림만 실어요)" % p)
    return out


def cycles(addrs, limit=20):
    """행끼리의 참조 순환(에린 → 미아 → 에린). 소속에는 순환이 없다 — 참조에서만."""
    edges = {}
    for a in addrs:
        if a["ok"] and a["kind"] in ("row", "cell"):
            s, t = "%s#%s" % (a["src"][0], a["src"][1]), "%s#%s" % (a["path"], a["row"])
            edges.setdefault(s, set()).add(t)
    found, seen_sets, state = [], set(), {}

    def dfs(u, stack):
        state[u] = 1
        stack.append(u)
        for v in sorted(edges.get(u, ())):
            if state.get(v) == 1:
                cyc = stack[stack.index(v):] + [v]
                key = frozenset(cyc)
                if key not in seen_sets and len(found) < limit:
                    seen_sets.add(key); found.append(cyc)
            elif not state.get(v):
                dfs(v, stack)
        stack.pop()
        state[u] = 2

    for u in sorted(edges):
        if not state.get(u):
            dfs(u, [])
    return found

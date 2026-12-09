#!/usr/bin/env python3
"""받기 — 탐색기에서 보낸 고침 · 주석 · 메모를 게임 폴더에 넣는다.

    python3 도구/받기.py "<게임 폴더>" <db 폴더 | edits.json>

    db 폴더   : ArtifactData list (collection edits) 를 out_dir 로 받은 것 — <폴더>/edits/*.json
    edits.json: 문서 data 들의 목록

문서 하나 = 파일(표) 하나의 초안. data = {game, path, base, sent, cmd, t, state(JSON 글)}
    state = {cells: {"행id.열": 값}, add: [{열: 값}], del: [행id], notes: {대상: 글}, memos: {대상: 글}}
    대상 = 주소에서 @ 를 뗀 것(경로#조각). path 가 "" 인 문서는 게임 전체 메모.

- 보낸(sent) 문서만, 이 게임 것만 처리한다.
- 고침(cells · add · del)은 그 표의 판본(base)이 지금 파일과 같을 때만 쓴다. 다르면 건너뛰고 알린다.
- id 칸은 고치지 않는다 — 이름바꾸기.py 로(주소 · 소속 폴더까지 같이 바뀐다).
- 주석은 주석.csv 에 쓴다(빈 글이면 지운다). 메모는 쓰지 않고 「할 일」로 찍는다 — 클로드가 처리한다.
- 쓰기 전에 바뀌는 파일 한 벌을 쓰레기통에 둔다. 끝 줄에 처리한 문서 id 를 JSON 으로 찍는다(db 에서 지울 것).
"""
import glob, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 주소 as A


def read_docs(arg):
    if not os.path.isdir(arg):
        return json.load(open(arg, encoding="utf-8"))
    docs = []
    for f in sorted(glob.glob(os.path.join(arg, "edits", "*.json"))):
        o = json.load(open(f, encoding="utf-8"))
        d = o.get("data", o) if isinstance(o, dict) else o
        d["_id"] = os.path.basename(f)[:-5]
        docs.append(d)
    return docs


def apply_table(rows, st, log):
    """날 행들에 cells · del · add 를 넣는다. 바뀌었으면 True."""
    head = [A.nfc(c.strip()) for c in rows[0]]
    idx = lambda: {A.nfc(r[0].strip()): i for i, r in reversed(list(enumerate(rows))) if i and r and r[0].strip()}
    changed, at = False, idx()
    for key, v in (st.get("cells") or {}).items():
        rid, _, col = key.partition(".")
        if rid not in at:
            log.append("  건너뜀: 「%s」 행이 없어요" % rid); continue
        if col not in head:
            log.append("  건너뜀: 「%s」 열이 없어요" % col); continue
        j = head.index(col)
        if j == 0:
            log.append("  건너뜀: id 칸(%s)은 고치지 않아요 — 이름바꾸기.py 로" % rid); continue
        r = rows[at[rid]]
        r.extend([""] * (j + 1 - len(r)))
        if r[j] != v:
            log.append("  고침 %s.%s: %r → %r" % (rid, col, r[j], v)); r[j] = v; changed = True
    gone = set(st.get("del") or [])
    if gone:
        keep = [rows[0]] + [r for r in rows[1:] if not (r and A.nfc(r[0].strip()) in gone)]
        for rid in gone:
            log.append(("  행 뺌 %s" % rid) if rid in at else ("  건너뜀: 뺄 「%s」 행이 없어요" % rid))
        if len(keep) != len(rows):
            rows[:] = keep; changed = True
    at = idx()
    for new in st.get("add") or []:
        rid = (new.get(head[0]) or "").strip()
        if not rid:
            log.append("  건너뜀: id 가 빈 새 행"); continue
        if rid in at:
            log.append("  건너뜀: 새 행 id 「%s」 가 이미 있어요" % rid); continue
        rows.append([str(new.get(c, "")) for c in head]); at[rid] = len(rows) - 1
        log.append("  행 더함 %s" % rid); changed = True
    return changed


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    g = A.load(sys.argv[1])
    root, game = g["root"], A.nfc(os.path.basename(g["root"].rstrip("/")))
    docs = [d for d in read_docs(sys.argv[2]) if d.get("sent")]
    other = [d for d in docs if A.nfc(d.get("game", "")) != game]
    docs = [d for d in docs if A.nfc(d.get("game", "")) == game]
    if other:
        print("다른 게임 문서 %d개는 건너뜀" % len(other))
    if not docs:
        print("보낸 문서가 없어요."); print("[]"); return
    writes, notes, memos, log, done = {}, {}, [], [], []
    for d in docs:
        p = A.nfc(d.get("path") or "")
        try:
            st = json.loads(d["state"]) if isinstance(d.get("state"), str) else (d.get("state") or {})
        except ValueError:
            print("읽지 못한 문서: %s" % d.get("_id")); continue
        done.append(d.get("_id"))
        cmd = d.get("cmd") or ""
        for k, v in (st.get("memos") or {}).items():
            if (v or "").strip():
                memos.append({"대상": "@" + k if k else "(게임 전체)", "메모": v.strip(), "명령": cmd})
        for k, v in (st.get("notes") or {}).items():
            notes[A.note_key("@" + k)] = (v or "").strip()
        if not (st.get("cells") or st.get("add") or st.get("del")):
            continue
        f = g["files"].get(p)
        if not f or f["kind"] != "table":
            log.append("%s — 표가 없어요. 고침 건너뜀" % p); continue
        if d.get("base") != A.file_stamp(f["full"]):
            n = len(st.get("cells") or {}) + len(st.get("add") or []) + len(st.get("del") or [])
            log.append("%s — 보낸 뒤 파일이 바뀌어(판본 %s → %s) 직접 고침 %d개를 건너뜀. 사람에게 다시 해 달라고 해요." % (p, d.get("base"), A.file_stamp(f["full"]), n))
            continue
        rows = writes.get(p) or A.read_raw(f["full"])
        log.append(p)
        if apply_table(rows, st, log):
            writes[p] = rows
    nfull = os.path.join(root, A.NOTES)
    nrows = A.read_raw(nfull) if os.path.exists(nfull) else [["주소", "글", "날짜"]]
    nchanged = False
    if notes:
        at = {A.note_key(r[0]): i for i, r in enumerate(nrows) if i and r and r[0].strip()}
        drop = set()
        for k, v in notes.items():
            if k in at:
                r = nrows[at[k]]; r.extend([""] * (3 - len(r)))
                if not v: drop.add(at[k]); log.append("주석 지움 @%s" % k); nchanged = True
                elif r[1] != v: r[1], r[2] = v, time.strftime("%Y-%m-%d"); log.append("주석 고침 @%s" % k); nchanged = True
            elif v:
                nrows.append(["@" + k, v, time.strftime("%Y-%m-%d")]); log.append("주석 더함 @%s" % k); nchanged = True
        nrows = [r for i, r in enumerate(nrows) if i not in drop]
    paths = list(writes) + ([A.NOTES] if nchanged else [])
    if paths:
        print("백업: " + A.backup(root, paths, "받기 전"))
        for p, rows in writes.items():
            A.write_raw(os.path.join(root, p), rows)
        if nchanged:
            A.write_raw(nfull, nrows)
    print("\n".join(log) if log else "쓸 고침 · 주석이 없어요.")
    if memos:
        print("\n할 일 — 메모 %d개 (메모대로 CSV 를 고치고, 점검 → 탐색기 다시 만들어 올린다):" % len(memos))
        print(json.dumps(memos, ensure_ascii=False, indent=1))
    print("\n다음: python3 도구/점검.py \"%s\" → python3 도구/탐색기생성.py \"%s\" → 같은 주소에 올리기 → 문서 지우기" % (sys.argv[1], sys.argv[1]))
    print(json.dumps(done, ensure_ascii=False))


if __name__ == "__main__":
    main()

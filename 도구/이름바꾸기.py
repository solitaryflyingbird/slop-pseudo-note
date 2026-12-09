#!/usr/bin/env python3
"""이름바꾸기 — 파일 이름이나 행 id 를 바꾸고, 그걸 가리키는 주소 · 딸린 소속 폴더 · 주석을 전부 같이 고친다.

    python3 도구/이름바꾸기.py "<게임>" 상태/장비.csv 상태/무기.csv        파일 (딸린 폴더 상태/장비/ 도 상태/무기/ 로)
    python3 도구/이름바꾸기.py "<게임>" 상태/장비.csv#검01 검01a            행 id (딸린 폴더 상태/장비/검01/ 도)
    … --미리보기                                                          바꿀 것만 찍고 쓰지 않는다

바꾸기 전에 건드리는 파일 · 폴더 한 벌을 쓰레기통에 둔다. 끝나면 점검 → 탐색기 다시 만들기.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 주소 as A


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--미리보기" in sys.argv
    if len(args) != 3:
        sys.exit(__doc__)
    g = A.load(args[0])
    root, F = g["root"], g["files"]
    old, new = A.nfc(args[1].lstrip("@")), A.nfc(args[2].lstrip("@"))
    moves, idchg = [], None
    if "#" in old:                                     # 행 id
        T, a = old.split("#", 1)
        b = new
        if T not in F or F[T]["kind"] != "table":
            sys.exit("표가 없어요: %s" % T)
        if A.find_row(F[T], a) < 0:
            sys.exit("%s 에 「%s」 행이 없어요" % (T, a))
        if not b or "." in b or "#" in b or "/" in b or " " in b:
            sys.exit("새 id 에는 빈칸 · 점 · # · / 를 쓰지 않아요: %r" % b)
        if A.find_row(F[T], b) >= 0:
            sys.exit("%s 에 「%s」 행이 이미 있어요" % (T, b))
        base = T[:-4]
        own_old, own_new = base + "/" + a, base + "/" + b

        def fn(path, frag):
            if path == T and (frag == a or frag.startswith(a + ".")):
                return path, b + frag[len(a):]
            if path.startswith(own_old + "/"):
                return own_new + path[len(own_old):], frag
            return None
        idchg = (T, a, b)
        if os.path.isdir(os.path.join(root, own_old)):
            moves.append((own_old, own_new))
    else:                                              # 파일
        O, N = old, new
        if O not in F:
            sys.exit("파일이 없어요(싣는 파일만 바꿔요): %s" % O)
        if N in F or os.path.exists(os.path.join(root, N)):
            sys.exit("이미 있어요: %s" % N)
        if os.path.splitext(O)[1].lower() != os.path.splitext(N)[1].lower():
            sys.exit("확장자를 바꾸지 않아요: %s → %s" % (O, N))
        if any(c in N for c in " ;,()#"):
            sys.exit("파일 경로에 빈칸 · ; , ( ) # 를 쓰지 않아요: %s" % N)
        fo, fnw = O[:-4], N[:-4]
        csvf = O.lower().endswith(".csv")

        def fn(path, frag):
            if path == O:
                return N, frag
            if csvf and path.startswith(fo + "/"):
                return fnw + path[len(fo):], frag
            return None
        moves.append((O, N))
        if csvf and os.path.isdir(os.path.join(root, fo)):
            moves.append((fo, fnw))

    writes, n = {}, 0
    for p, f in F.items():
        if f["kind"] != "table":
            continue
        rows, ch = A.read_raw(f["full"]), 0
        for r in rows:
            for j, c in enumerate(r):
                c2 = A.rewrite_cell(c, fn)
                if c2 != c:
                    r[j] = c2; ch += 1
        if idchg and p == idchg[0]:
            for r in rows[1:]:
                if r and A.nfc(r[0].strip()) == idchg[1]:
                    r[0] = idchg[2]; ch += 1; break
        if ch:
            writes[p] = rows; n += ch
            print("  %s — 칸 %d" % (p, ch))
    nfull, nrows, nch = os.path.join(root, A.NOTES), None, 0
    if os.path.exists(nfull):
        nrows = A.read_raw(nfull)
        for r in nrows[1:]:
            if r and r[0].strip().startswith("@"):
                path, _, frag = A.note_key(r[0]).partition("#")
                res = fn(path, frag)
                if res:
                    r[0] = "@" + res[0] + ("#" + res[1] if res[1] else ""); nch += 1
        if nch:
            print("  %s — 주석 %d" % (A.NOTES, nch))
    for s, d in moves:
        print("  옮김 %s → %s" % (s, d))
    print("%s → %s : 칸 %d · 주석 %d · 옮김 %d" % (old, new, n, nch, len(moves)))
    if dry:
        print("(미리보기 — 아무것도 안 썼어요)"); return
    print("백업: " + A.backup(root, list(writes) + ([A.NOTES] if nch else []) + [s for s, _ in moves], "이름바꾸기 전"))
    for p, rows in writes.items():
        A.write_raw(os.path.join(root, p), rows)
    if nch:
        A.write_raw(nfull, nrows)
    for s, d in moves:
        dst = os.path.join(root, d); os.makedirs(os.path.dirname(dst) or root, exist_ok=True)
        os.rename(os.path.join(root, s), dst)
    print("다음: python3 도구/점검.py \"%s\" → 탐색기 다시 만들기" % args[0])


if __name__ == "__main__":
    main()

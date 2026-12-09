#!/usr/bin/env python3
"""탐색기생성 — 게임 폴더 → 링크 탐색기 아티팩트(읽기 전용).

    python3 도구/탐색기생성.py "<게임 폴더>" [--out=<폴더>]

    python3 도구/탐색기생성.py "<게임 폴더>" --올렸음      발행한 뒤: 지금 표들을 「기준」으로 적는다

출력(기본 <게임>/탐색기/): index.html + img/(그림 사본) + files.json(발행할 그림 목록) + 기준.json(--올렸음).
발행: index.html 을 페이지로, files.json 의 목록을 files 로, root 는 출력 폴더.
      처음에는 capabilities {"db": {}, "comments": {}} (편집 초안 · 보내기 알림). 다시 올릴 때는 넘기지 않는다.
탐색기는 기준.json(마지막으로 올린 때) 이후 바뀐 칸 · 행을 칠한다. 올린 뒤 --올렸음 으로 기준을 옮긴다.
만들 때 점검 결과를 찍고, 페이지 스크립트를 node 로 굴려 본다(페이지점검.js).
"""
import hashlib, json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import 주소 as A
import 점검


def model(g, an):
    F, files, imgs = g["files"], {}, {}
    for p, f in F.items():
        o = an["owners"][p]
        d = {"k": f["kind"], "own": {"p": o["path"], "r": o["row"]} if o else None}
        if f["kind"] == "table":
            d.update(cols=f["cols"], rows=an["cells"][p], li=A.label_col(f), base=A.file_stamp(f["full"]))
        elif f["kind"] == "json":
            d.update(data=f["data"], err=f["err"])
        else:
            raw = open(f["full"], "rb").read()
            src = "img/%s%s" % (hashlib.sha1(raw).hexdigest()[:12], os.path.splitext(p)[1].lower())
            imgs[src] = f["full"]
            d.update(src=src, size=len(raw))
        files[p] = d
    addrs = [{"raw": a["raw"], "ok": a["ok"], "err": a["err"], "ph": a["ph"], "k": a["kind"], "p": a["path"],
              "r": a["row"], "c": a["col"], "lb": a["label"], "v": a["value"] if a["kind"] == "json" else None, "s": a["src"]}
             for a in an["addrs"]]
    name = os.path.basename(g["root"].rstrip("/"))
    return {"game": A.nfc(name), "stamp": A.stamp(g), "made": time.strftime("%Y-%m-%d %H:%M"),
            "files": files, "addrs": addrs, "probs": an["problems"], "cycles": an["cycles"],
            "notes": g["notes"], "links": an["links"], "chg": {}}, imgs


def snapshot(g):
    """표마다 {행id: {열: 값}} — 바뀐 칸을 칠할 기준."""
    out = {}
    for p, f in g["files"].items():
        if f["kind"] == "table":
            out[p] = {r[0]: dict(zip(f["cols"], r)) for r in reversed(f["rows"]) if r and r[0]}
    return out


def diff(base, now):
    """기준 → 지금. {표: {new: 새 표?, rows: [새 행 id], cells: ["행id.열"]}}"""
    out = {}
    for p, rows in now.items():
        if p not in base:
            out[p] = {"new": True, "rows": [], "cells": []}; continue
        b, nr, nc = base[p], [], []
        for rid, r in rows.items():
            if rid not in b:
                nr.append(rid); continue
            nc += ["%s.%s" % (rid, c) for c, v in r.items() if b[rid].get(c, "") != v and c in b[rid] or (c not in b[rid] and v)]
        if nr or nc:
            out[p] = {"new": False, "rows": nr, "cells": nc}
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    outs = [a[6:] for a in sys.argv[1:] if a.startswith("--out=")]
    if len(args) != 1:
        sys.exit(__doc__)
    g = A.load(args[0])
    out = os.path.abspath(outs[0] if outs else os.path.join(g["root"], "탐색기"))
    basef = os.path.join(out, "기준.json")
    if "--올렸음" in sys.argv:
        os.makedirs(out, exist_ok=True)
        json.dump(snapshot(g), open(basef, "w", encoding="utf-8"), ensure_ascii=False)
        print("기준을 옮겼어요: %s — 다음 판부터 이때 이후 바뀐 칸만 칠해요" % basef); return
    an = A.analyze(g)
    n = 점검.report(g, an, quiet=True)
    data, imgs = model(g, an)
    if os.path.exists(basef):
        data["chg"] = diff(json.load(open(basef, encoding="utf-8")), snapshot(g))
    os.makedirs(os.path.join(out, "img"), exist_ok=True)
    for src, full in imgs.items():
        dst = os.path.join(out, src)
        if not os.path.exists(dst):
            shutil.copyfile(full, dst)
    tpl = open(os.path.join(HERE, "탐색기틀.html"), encoding="utf-8").read()
    js = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    esc = data["game"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    html = tpl.replace("%TITLE%", esc).replace("/*%DATA%*/null", js)
    tmp = os.path.join(out, "index.html.tmp")
    open(tmp, "w", encoding="utf-8").write(html)
    os.replace(tmp, os.path.join(out, "index.html"))
    json.dump(sorted(imgs), open(os.path.join(out, "files.json"), "w"), ensure_ascii=False)
    size = len(html.encode()) + sum(os.path.getsize(f) for f in imgs.values())
    print("생성: %s/index.html — 「%s」 판본 %s · 그림 %d · %.1fMB" % (out, data["game"], data["stamp"], len(imgs), size / 1e6))
    chk = os.path.join(HERE, "페이지점검.js")
    if shutil.which("node"):
        r = subprocess.run(["node", chk, os.path.join(out, "index.html")], capture_output=True, text=True)
        if r.returncode:
            print(r.stdout.strip()); sys.exit("페이지 점검에 걸렸어요 — 발행하지 마세요.")
        print("페이지 점검 통과")
    else:
        print("node 가 없어 페이지 점검을 건너뛰었어요")
    if n["깨짐"]:
        print("깨진 주소가 %d개 있어요 — python3 도구/점검.py \"%s\" 로 보고 사람에게 알려요(탐색기에도 빨갛게 보여요)." % (n["깨짐"], args[0]))
    nchg = sum(len(v["rows"]) + len(v["cells"]) + (1 if v["new"] else 0) for v in data["chg"].values())
    if nchg:
        print("지난 기준 이후 바뀐 곳 %d — 탐색기에 칠해져요" % nchg)
    print("\n발행: Artifact publish file_path=%s/index.html, root=%s, files=files.json 의 목록." % (out, out))
    print("  처음이면 url 없이 + capabilities {\"db\": {}, \"comments\": {}} → 주소를 「%s」 에 적는다." % os.path.join(g["root"], "탐색기 주소.txt"))
    print("  다시 올릴 때는 그 주소로, capabilities 는 넘기지 않는다. 올린 뒤: python3 도구/탐색기생성.py \"%s\" --올렸음" % args[0])


if __name__ == "__main__":
    main()

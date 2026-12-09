// 누르기.test.js — 시험 게임으로 탐색기를 만들어 진짜 크롬에서 연 뒤
//   1) 단추를 전부 눌러 보고(누를 때마다 새로 불러옴), 새로 생긴 단추도 한 번씩 더 누른다
//   2) 탐색 시나리오: 파일 → 몬스터 → 드롭 칩 → 이 표로 가기 → ↑ 위로(행 강조) → ← → → ↑↑(파일 목록) · Alt 단축키
//   3) 폰 폭(400)에서 가로로 넘치지 않는지, 검사기가 아래 시트로 뜨는지
// 페이지 스크립트 오류가 하나라도 나면 실패. 필요한 것: puppeteer-core 와 크롬(없으면 건너뜀).
const path = require("path"), fs = require("fs"), os = require("os"), { execFileSync } = require("child_process");
let puppeteer;
try { puppeteer = require(fs.existsSync(path.join(os.homedir(), "node_modules/puppeteer-core")) ? path.join(os.homedir(), "node_modules/puppeteer-core") : "puppeteer-core"); }
catch (e) { console.log("건너뜀: puppeteer-core 가 없어요."); process.exit(0); }
const CHROME = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/chromium"].find(fs.existsSync);
if (!CHROME) { console.log("건너뜀: 크롬이 없어요."); process.exit(0); }

const ROOT = path.resolve(__dirname, "..");
const T = fs.mkdtempSync(path.join(os.tmpdir(), "수도노트누르기-")), G = path.join(T, "가 게임");
execFileSync("python3", [path.join(ROOT, "시험/주소.py"), "--만들기", G]);
execFileSync("python3", [path.join(ROOT, "도구/탐색기생성.py"), G], { stdio: "pipe" });
const FILE = "file://" + path.join(G, "탐색기/index.html");
const SEL = "button:not([disabled])";
let pass = 0, fail = 0;
const ok = (name, cond, detail) => { if (cond) pass++; else { fail++; console.log("✗", name, detail === undefined ? "" : JSON.stringify(detail)); } };

(async () => {
  const b = await puppeteer.launch({ executablePath: CHROME, headless: "new" });
  const page = async w => {
    const p = await b.newPage(); const errs = [];
    p.on("pageerror", e => errs.push(e.message.split("\n")[0]));
    await p.setViewport({ width: w, height: 900 });
    await p.goto(FILE); await new Promise(r => setTimeout(r, 300));
    return [p, errs];
  };
  // 1) 다 눌러 보기
  for (const w of [1280, 400]) {
    const [p, errs] = await page(w);
    const n = await p.evaluate(s => document.querySelectorAll(s).length, SEL);
    for (let i = 0; i < n; i++) {
      await p.goto(FILE); errs.length = 0;
      const label = await p.evaluate((s, i) => { const e = document.querySelectorAll(s)[i]; if (!e) return null; e.click(); return (e.textContent || e.className).trim().slice(0, 20); }, SEL, i);
      if (label === null) continue;
      const m = await p.evaluate(s => document.querySelectorAll(s).length, SEL);
      for (let j = 0; j < Math.min(m, 80); j++) await p.evaluate((s, j) => { const e = document.querySelectorAll(s)[j]; if (e) e.click(); }, SEL, j);
      ok(`${w}px 누르기 ${JSON.stringify(label)}`, !errs.length, [...new Set(errs)]);
    }
    await p.close();
  }
  // 2) 탐색 시나리오
  {
    const [p, errs] = await page(1280);
    const where = () => p.evaluate(() => document.querySelector(".where").textContent.replace(/\s+/g, ""));
    const click = (sel, text) => p.evaluate((sel, text) => { const e = [...document.querySelectorAll(sel)].find(x => !text || x.textContent.includes(text)); if (!e) return false; e.click(); return true; }, sel, text);
    ok("처음은 첫 표", (await where()) === "파일›넘침.csv" || (await where()).startsWith("파일›"), await where());
    ok("파일 나무에 몬스터", await click(".files .t-item", "몬스터.csv"));
    ok("몬스터 표", (await where()) === "파일›몬스터.csv", await where());
    ok("소속 들여쓰기", await p.evaluate(() => [...document.querySelectorAll(".files .t-item")].some(e => e.textContent.includes("슬라임 ›") && e.textContent.includes("드롭.csv"))));
    ok("드롭 칩", await click(".sheet .chip", "드롭.csv"));
    ok("검사기에 드롭 표", await p.evaluate(() => document.querySelector("#insp h2").textContent.includes("드롭.csv")));
    ok("이 표로 가기", await click("#insp .go", "가기"));
    ok("소속 경로", (await where()) === "파일›몬스터.csv›슬라임›드롭.csv", await where());
    ok("칸 칩 → 장비 행 · 칸 강조", await click(".sheet .chip", "검01.공격력") && await p.evaluate(() => document.querySelector("#insp dd.hit") && document.querySelector("#insp dd.hit").textContent === "12"));
    ok("가리키는 곳 → 그 행", await click("#insp .src", "인물.csv#에린") && await p.evaluate(() => document.querySelector("#insp h2").textContent.startsWith("에린")));
    await click('[data-nav="up"]');
    ok("↑ 위로 → 몬스터 표 슬라임 강조", (await where()) === "파일›몬스터.csv" && await p.evaluate(() => (document.querySelector("tr.hit") || {}).textContent.includes("슬라임")), await where());
    await click('[data-nav="back"]');
    ok("← 뒤로 → 검사기도 되돌림", (await where()).endsWith("드롭.csv") && await p.evaluate(() => document.querySelector("#insp h2").textContent.startsWith("에린")), await where());
    await click('[data-nav="fwd"]');
    ok("→ 앞으로", (await where()) === "파일›몬스터.csv", await where());
    await p.keyboard.down("Alt"); await p.keyboard.press("ArrowUp"); await p.keyboard.up("Alt");
    ok("Alt+↑ → 파일 목록", (await where()) === "파일" && await p.evaluate(() => document.querySelector('[data-nav="up"]').disabled), await where());
    await p.keyboard.down("Alt"); await p.keyboard.press("ArrowLeft"); await p.keyboard.up("Alt");
    ok("Alt+← ", (await where()) === "파일›몬스터.csv", await where());
    ok("위치 표시줄 조각", await click(".where button", "파일") && (await where()) === "파일");
    ok("파일 목록에서 들어가기", await click("#mv .t-item", "인물.csv") && (await where()) === "파일›인물.csv");
    ok("깨진 칩", await click(".sheet .chip.bad", "없는것") && await p.evaluate(() => document.querySelector("#insp .err").textContent.includes("행이 없어요")));
    ok("자리표시자는 칩이 아님", await p.evaluate(() => !document.querySelector("button.chip.ph")));
    await p.type("#q", "견습");
    ok("찾기", await p.evaluate(() => document.querySelectorAll(".sheet tbody tr").length === 1 && document.getElementById("cnt").textContent.includes("/")));
    ok("찾는 동안 입력칸 유지", await p.evaluate(() => document.activeElement && document.activeElement.id === "q"));
    await p.evaluate(() => { const q = document.getElementById("q"); q.value = ""; q.dispatchEvent(new Event("input")); });
    const sortName = () => p.evaluate(() => [...document.querySelectorAll(".sheet th")].find(th => th.textContent.includes("이름")).querySelector(".sb").click());
    await sortName(); await sortName();
    ok("정렬 ▼", await p.evaluate(() => document.querySelector(".sheet th").parentElement.textContent.includes("▼")));
    ok("열 머리 → 열 검사기", await click(".sheet th button", "이름") && await p.evaluate(() => document.querySelector("#insp h2").textContent === "이름 열"));
    ok("칸 누르기 → 그 칸", await p.evaluate(() => { document.querySelector('.sheet td[data-c="1"]').click(); return document.querySelector("#insp .isub").textContent.includes("이름 칸"); }));
    ok("읽기 전용: 보내기 막대 없음 · 편집 칸 없음", await p.evaluate(() => document.getElementById("bar").hidden && !document.querySelector("#insp textarea")));
    ok("점검 단추", await click("#pbtn") && await p.evaluate(() => document.querySelectorAll("#insp ul.probs li").length > 5));
    ok("오류 없음", !errs.length, errs);
    await p.close();
  }
  // 3) 폰
  {
    const [p, errs] = await page(400);
    const over = () => p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    ok("폰: 파일 나무 숨김", await p.evaluate(() => getComputedStyle(document.getElementById("files")).display === "none"));
    ok("폰: 검사기 처음엔 숨김", await p.evaluate(() => getComputedStyle(document.getElementById("insp")).display === "none"));
    await p.evaluate(() => document.querySelector('[data-nav="up"]').click());
    await p.evaluate(() => [...document.querySelectorAll("#mv .t-item")].find(e => e.textContent.includes("인물.csv")).click());
    ok("폰: 표 머리 sticky · 첫 행을 가리지 않음", await p.evaluate(() => {
      const th = document.querySelector(".sheet th"), tr = document.querySelector(".sheet tbody tr");
      return getComputedStyle(th).position === "sticky" && th.getBoundingClientRect().bottom <= tr.getBoundingClientRect().top + 1;
    }));
    await p.evaluate(() => document.querySelector(".sheet .chip").click());
    ok("폰: 칩 → 아래 시트", await p.evaluate(() => { const s = getComputedStyle(document.getElementById("insp")); return s.display !== "none" && s.position === "fixed"; }));
    await p.evaluate(() => document.querySelector("#insp .close").click());
    ok("폰: 닫기", await p.evaluate(() => getComputedStyle(document.getElementById("insp")).display === "none"));
    ok("폰: 가로 넘침 없음", (await over()) <= 0, await over());
    await p.evaluate(() => document.querySelector('[data-nav="up"]').click());
    ok("폰: 다시 위로 → 파일 목록", await p.evaluate(() => document.querySelectorAll("#mv .t-item").length > 5) && (await over()) <= 0);
    ok("폰: 오류 없음", !errs.length, errs);
    await p.close();
  }
  // 4) 편집 — 가짜 db · 댓글(localStorage 에 둬서 새로 불러도 남는다)
  {
    const p = await b.newPage(); const errs = [];
    p.on("pageerror", e => errs.push(e.message.split("\n")[0]));
    await p.evaluateOnNewDocument(() => {
      const store = JSON.parse(localStorage.getItem("fakedb") || "{}"), save = () => localStorage.setItem("fakedb", JSON.stringify(store));
      const db = { doc: id => ({ set: async v => { store[id] = JSON.parse(JSON.stringify(v)); save(); }, delete: async () => { delete store[id]; save(); } }),
        collection: name => ({ get: async () => ({ docs: Object.entries(store).filter(([k]) => k.startsWith(name + "/")).map(([k, v]) => ({ id: k, data: () => v })) }) }) };
      const cm = { anchorFor: async () => ({}), sendToClaude: async o => { const a = JSON.parse(localStorage.getItem("pings") || "[]"); a.push(o.text); localStorage.setItem("pings", JSON.stringify(a)); } };
      window.claude = { use: async n => n === "db" ? db : n === "comments" ? cm : null };
    });
    await p.setViewport({ width: 1280, height: 900 });
    await p.goto(FILE); await p.evaluate(() => localStorage.clear()); await p.reload(); await new Promise(r => setTimeout(r, 300));
    const store = () => p.evaluate(() => Object.values(JSON.parse(localStorage.getItem("fakedb") || "{}")));
    const wait = ms => new Promise(r => setTimeout(r, ms));
    const click = (sel, text) => p.evaluate((sel, text) => { const e = [...document.querySelectorAll(sel)].find(x => !text || x.textContent.includes(text)); if (!e) return false; e.click(); return true; }, sel, text);
    const typeIn = async (sel, text) => { await p.evaluate(sel => { document.querySelector(sel).value = ""; }, sel); await p.type(sel, text); };
    ok("편집: 보내기 막대", await p.evaluate(() => !document.getElementById("bar").hidden));
    await click(".files .t-item", "장비.csv");
    await p.evaluate(() => { const tr = [...document.querySelectorAll(".sheet tbody tr")].find(r => r.textContent.startsWith("검01")); tr.querySelector('td[data-c="2"]').click(); });
    ok("편집: 칸 검사기에 값 칸", await p.evaluate(() => !!document.querySelector('#insp textarea[data-ek="val"]')));
    await typeIn("#ev", "15"); await typeIn("#em", "보스용으로 올려 줘"); await typeIn("#en", "기준 수치");
    await wait(400);
    ok("편집: 고친 칸 · 메모 · 주석 표시", await p.evaluate(() => { const td = document.querySelector("td.ed"); return td && td.textContent === "15" && td.classList.contains("mm") && td.classList.contains("nt"); }));
    ok("편집: id 칸은 못 고침", await p.evaluate(() => { const tr = [...document.querySelectorAll(".sheet tbody tr")].find(r => r.textContent.startsWith("검01")); tr.querySelector(".rid").click(); return !document.querySelector('#insp textarea[data-ek="val"]'); }));
    await click(".sheet th button", "공격력"); await typeIn("#en", "모든 무기 공통");
    await click(".tb .finfo");
    await p.evaluate(() => { const f = document.querySelectorAll("#insp [data-addf]"); f[0].value = "창05"; f[1].value = "창"; });
    await click("#insp [data-addrow]");
    ok("편집: 행 더하기", await p.evaluate(() => document.querySelector("tr.add") && document.querySelector("tr.add").textContent.includes("창05")));
    await p.evaluate(() => { document.querySelectorAll("#insp [data-addf]")[0].value = "검01"; });
    await click("#insp [data-addrow]");
    ok("편집: 겹친 id 거절", await p.evaluate(() => document.querySelectorAll("tr.add").length === 1 && !document.getElementById("toast").hidden));
    await click(".sheet .rid", "1.5E+03"); await click("#insp [data-delrow]");
    ok("편집: 행 빼기", await p.evaluate(() => [...document.querySelectorAll("tr.del")].some(r => r.textContent.includes("1.5E+03"))));
    await wait(1000);
    let docs = await store(), st = docs.length === 1 ? JSON.parse(docs[0].state) : {};
    ok("편집: db 문서 하나(표마다)", docs.length === 1 && docs[0].path === "상태/장비.csv" && docs[0].game === "가 게임" && !docs[0].sent && !!docs[0].base, docs.map(d => d.path));
    ok("편집: 초안 내용", st.cells && st.cells["검01.공격력"] === "15" && st.add.length === 1 && st.del[0] === "1.5E+03" && !!st.memos["상태/장비.csv#검01.공격력"] && st.notes["상태/장비.csv#*.공격력"] === "모든 무기 공통", st);
    ok("편집: 명령 짐작", await p.evaluate(() => document.getElementById("cmd").value === "메모대로"));
    await click("#send"); await wait(400);
    docs = await store();
    const pings = await p.evaluate(() => JSON.parse(localStorage.getItem("pings") || "[]"));
    ok("편집: 보내기 알림", pings.length === 1 && pings[0].startsWith("[수도노트 보내기] 명령: 메모대로") && pings[0].includes("검01.공격력=15") && pings[0].includes("행 더함 창05"), pings);
    ok("편집: 보낸 표시", docs[0].sent === true && await p.evaluate(() => document.getElementById("pend").textContent.includes("보낸 것") && document.getElementById("send").disabled));
    await p.reload(); await wait(400);
    ok("편집: 새로 불러도 초안", await p.evaluate(() => { document.querySelector('.files .t-item[data-go="상태/장비.csv"]').click(); return !!document.querySelector("td.ed.sent") && !!document.querySelector(".t-item .dot.sent"); }));
    await p.evaluate(() => { const s = JSON.parse(localStorage.getItem("fakedb")); Object.values(s)[0].base = "옛판본"; localStorage.setItem("fakedb", JSON.stringify(s)); });
    await p.reload(); await wait(400);
    ok("편집: 표가 바뀌었으면 옛 고침 버림 · 메모는 남김", await p.evaluate(() => { document.querySelector('.files .t-item[data-go="상태/장비.csv"]').click(); return !document.querySelector("td.ed") && !!document.querySelector("td.mm") && document.getElementById("toast").textContent.includes("버렸어요"); }));
    await click('[data-nav="up"]'); await typeIn("#gmemo", "상점 표 만들어 줘"); await wait(1000);
    ok("편집: 게임 전체 메모", (await store()).some(d => d.path === "" && JSON.parse(d.state).memos[""] === "상점 표 만들어 줘"));
    await p.setViewport({ width: 400, height: 800 }); await click("#mv .t-item", "인물.csv"); await click(".sheet .chip"); await wait(100);
    ok("편집: 폰 가로 넘침 없음 · 시트는 막대 위", (await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0 && await p.evaluate(() => document.getElementById("insp").getBoundingClientRect().bottom <= document.getElementById("bar").getBoundingClientRect().top + 1));
    ok("편집: 오류 없음", !errs.length, errs);
    await p.close();
  }
  // 5) 열연결 — 열 머리 표시 · 열 → 행 · 행 → 열로 쓰는 곳 · 깨진 열연결
  {
    const G2 = path.join(T, "열 게임"), bom = "﻿";
    const wf = (p, s) => { fs.mkdirSync(path.dirname(path.join(G2, p)), { recursive: true }); fs.writeFileSync(path.join(G2, p), bom + s); };
    wf("상태/능력치.csv", "id,이름\n학력,학력\n체력,체력\n");
    wf("상태/활동.csv", "id,이름,학력,체력,매력\n학원,입시 학원,+5,-2,\n");
    wf("열연결.csv", "표,열,id 표\n@상태/활동.csv,학력; 체력; 매력,@상태/능력치.csv\n");
    execFileSync("python3", [path.join(ROOT, "도구/탐색기생성.py"), G2], { stdio: "pipe" });
    const p = await b.newPage(); const errs = [];
    p.on("pageerror", e => errs.push(e.message.split("\n")[0]));
    await p.setViewport({ width: 1280, height: 900 });
    await p.goto("file://" + path.join(G2, "탐색기/index.html")); await new Promise(r => setTimeout(r, 300));
    const click = (sel, text) => p.evaluate((sel, text) => { const e = [...document.querySelectorAll(sel)].find(x => !text || x.textContent.includes(text)); if (!e) return false; e.click(); return true; }, sel, text);
    await click(".files .t-item", "활동.csv");
    ok("열연결: 머리 표시 · 깨진 열", await p.evaluate(() => { const th = [...document.querySelectorAll(".sheet th")]; const by = n => th.find(x => x.textContent.startsWith(n)); return by("학력").classList.contains("lk") && !by("학력").classList.contains("bad") && by("매력").classList.contains("bad") && !by("이름").classList.contains("lk"); }));
    await click(".sheet th button", "학력");
    ok("열연결: 열 검사기에 행", await p.evaluate(() => !!document.querySelector("#insp .src") && document.querySelector("#insp .src").textContent.includes("능력치.csv#학력")));
    await click("#insp .src", "능력치.csv#학력");
    ok("열연결: 열 → 그 행", await p.evaluate(() => document.querySelector("#insp h2").textContent.startsWith("학력")));
    ok("열연결: 행에 열로 쓰는 곳", await p.evaluate(() => [...document.querySelectorAll("#insp [data-cp]")].some(x => x.textContent.includes("활동.csv · 학력 열"))));
    await click("#insp [data-cp]");
    ok("열연결: 열로 쓰는 곳 → 열 검사기(같은 표면 정렬)", await p.evaluate(() => document.querySelector("#insp h2").textContent === "학력 열" && !document.querySelector("#insp .go") && !!document.querySelector("#insp [data-sort]")));
    await click(".files .t-item", "능력치.csv"); await click(".sheet .rid", "체력"); await click("#insp [data-cp]");
    ok("열연결: 다른 표의 열 검사기 → 가기 단추", await p.evaluate(() => document.querySelector("#insp h2").textContent === "체력 열" && !!document.querySelector("#insp .go") && !document.querySelector("#insp [data-sort]")));
    await click("#insp .go");
    ok("열연결: 가기 → 활동 표", await p.evaluate(() => document.querySelector(".where b").textContent.includes("활동.csv")));
    await click(".sheet th button", "매력");
    ok("열연결: 깨진 열 알림", await p.evaluate(() => document.querySelector("#insp .err") && document.querySelector("#insp .err").textContent.includes("「매력」 행이 없어요")));
    ok("열연결: 점검에 깨짐", await p.evaluate(() => document.getElementById("pbtn").classList.contains("bad")));
    ok("열연결: 오류 없음", !errs.length, errs);
    await p.close();
  }
  await b.close();
  console.log(`\n${pass} 통과 · ${fail} 실패   (임시 폴더 ${T})`);
  process.exit(fail ? 1 : 0);
})();

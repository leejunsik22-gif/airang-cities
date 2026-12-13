/* 197: 통계·외부 전송 전체 확인 (2026-12-04, 클로드 — 3AI HYO-004 피트 필수1·2, 제미나이 Q2 보완)
   실제 화면에서 아이 등록 → 학원 추가 → 저장 → 수정(학원 하나 더) → 삭제 → 다시 접속까지 누르고,
   ① 앱이 통계 함수에 넘긴 값 전체(모든 칸) ② 이 페이지가 바깥 주소로 보낸 요청 전체(주소·본문)를 모아 검사한다.
   가상 자료만 쓰고, 바깥 요청은 모두 막아 실제로는 아무것도 나가지 않는다. */
const { test, expect } = require("@playwright/test");
const KO = require("./_kidoff");
const fs = require("fs"), path = require("path");
const GU = ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"];
const NAME = "가상아이별명Z";
/* 허용 화면 이름(app viewName 과 같은 규칙) + 이벤트 이름 */
const OK_PATH = /^\/(|home|about|acas|ad|admin|bene|books|deals|elite|events|hosp|jobs|kinders|library|my|news|premium|region|saved|schools|sports|find|myev|move|기타|kid\/new|kid\/edit|aca|school|kinder)$/;

test("197 아이 등록·학원 추가·수정·삭제·재접속 — 통계 값 전체와 바깥 요청에 아이 정보 0건 (5개 구)", async ({ page }, info) => {
      test.skip(KO.KID_OFF, KO.WHY);
  test.skip(info.project.name !== "폰390", "한 번만");
  test.setTimeout(360000);
  const outside = [];
  page.on("request", (q) => { const u = new URL(q.url()); if (!/^(localhost|127\.0\.0\.1)$/.test(u.hostname)) outside.push({ url: q.url(), body: q.postData() || "" }); });
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  await page.addInitScript(() => { window.__gc = []; window.goatcounter = { count: (o) => window.__gc.push(JSON.parse(JSON.stringify(o))) }; });
  page.on("dialog", (d) => d.accept());
  const sent = [], picked = [], scs = [];
  const pull = async (g, step) => (await page.evaluate(() => window.__gc.splice(0))).forEach((o) => sent.push({ 구: g, 단계: step, ...o }));
  for (const g of GU) {
    await page.goto(`/${g}/`); await page.waitForLoadState("networkidle");
    await page.evaluate(() => { localStorage.setItem(NS + "edu.installDone", "1"); });
    const AC = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "data", g, "academies.json"), "utf8")).academies;
    const uniq = AC.filter((a) => AC.filter((b) => b.n === a.n).length === 1);
    const [a1, a2] = [uniq[0], uniq[1]].map((a) => ({ id: a.id, n: a.n }));
    const SC = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "data", g, "latest.json"), "utf8")).schools.find((x) => /초등학교$/.test(x.name));
    picked.push(a1.id, a2.id); scs.push(SC.code);
    /* 1. 새 아이 등록 + 학원 1개 + 저장 버튼 */
    await page.goto(`/${g}/#kid/new`); await page.waitForSelector(".kid-pics");
    await page.locator(".kid-pics button").nth(3).click(); await page.waitForTimeout(200);   /* 208i: 이름 칸 없음 → 그림 고르기 */
    await page.fill("#kq", SC.name); await page.waitForTimeout(400);
    await page.locator(`[onclick^="pickKidSchool"]`).first().click(); await page.waitForTimeout(300);
    await page.locator(`[onclick^="pickGrade"]`).first().click(); await page.waitForTimeout(300);
    await page.fill("#aq", a1.n); await page.waitForTimeout(400);
    await page.locator(`#ares [onclick^="pickAca"]`).first().click();
    await page.locator(`button[onclick^="saveKid"]`).first().click(); await page.waitForTimeout(800);
    await pull(g, "등록");
    const kid = await page.evaluate(() => (JSON.parse(localStorage.getItem(NS + "edu.kids") || "[]").slice(-1)[0] || {}).id);   /* 208i: 이름 없이 저장 — 마지막 아이 */
    expect(kid, "아이 저장됨").toBeTruthy();
    /* 2. 수정: 학원 하나 더 + 저장 */
    await page.goto(`/${g}/#kid/${kid}`); await page.waitForSelector(".kid-pics");
    await page.fill("#aq", a2.n); await page.waitForTimeout(400);
    await page.locator(`#ares [onclick^="pickAca"]`).first().click();
    await page.locator(`button[onclick^="saveKid"]`).first().click(); await page.waitForTimeout(800);
    await pull(g, "수정");
    /* 3. 다시 접속(새로 고침) — 예전 학원 한꺼번에 보내던 길이 살아나지 않는지 */
    await page.evaluate(() => localStorage.removeItem(NS + "edu.acaReported"));
    await page.goto(`/${g}/#home`); await page.reload(); await page.waitForLoadState("networkidle"); await page.waitForTimeout(800);
    await pull(g, "재접속");
    /* 4. 삭제 */
    await page.goto(`/${g}/#kid/${kid}`); await page.waitForSelector(".kid-pics");
    await page.locator(`button[onclick^="deleteKid"]`).first().click(); await page.waitForTimeout(800);
    await pull(g, "삭제");
    /* 5. 화면 이름 규칙 직접 실행: 옮기기 코드·검색어·일정 번호·모르는 주소 */
    for (const r of [`aca/${a1.id}`, `school/${SC.code}`, "kinder/가상유치원", "library/가상도서관", "move=QUJDREVGR0hJSktMTU5PUFFSU1RVVg", "find/가상검색어", "myev/ev123", `kid/${kid}`, "kid/new/sch99", "zzz/" + NAME, "acas?q=" + NAME, "home"]) {
      await page.evaluate((x) => { lastTracked = ""; trackView(x); }, r); await page.waitForTimeout(150);
    }
    await page.waitForTimeout(600); await pull(g, "규칙");
  }
  fs.mkdirSync("test-results", { recursive: true });
  fs.writeFileSync(path.join("test-results", "privacy197_sent.json"), JSON.stringify({ sent, outside }, null, 1));
  const all = JSON.stringify(sent) + JSON.stringify(outside);
  for (const bad of [NAME, "QUJDREVG", "가상검색어", "ev123", "sch99", "학원등록"]) expect(all, bad).not.toContain(bad);
  /* 학원 번호: 이벤트·화면 이름 어디에도 아이에게 넣은 학원 번호가 없어야 함 */
  const kidAca = sent.filter((o) => picked.some((id) => String(o.path).includes(id) || String(o.title).includes(id)));
  expect(kidAca, "학원 번호가 담긴 전송").toEqual([]);
  const kidSc = sent.filter((o) => scs.some((c) => String(o.path).includes(c) || String(o.title).includes(c)));
  expect(kidSc, "아이 학교 번호가 담긴 전송").toEqual([]);
  /* 아이 저장 흐름에서 나가는 이벤트는 이름만 */
  for (const o of sent.filter((x) => x.event)) expect(String(o.path)).toMatch(/^[가-힣a-zA-Z0-9→-]+$/);
  for (const o of sent.filter((x) => !x.event)) expect(String(o.path), "허용 화면 이름").toMatch(OK_PATH);
  /* 통계 함수에 넘긴 칸은 path·title·event 셋뿐 */
  for (const o of sent) expect(Object.keys(o).filter((k) => !["구", "단계"].includes(k)).sort().join(",")).toMatch(/^(event,)?path,title$/);
  expect(sent.filter((o) => o.단계 === "등록").length, "등록 단계 전송 있음").toBeGreaterThan(0);
  expect(sent.filter((o) => o.단계 === "규칙" && o.path === "/move").length, "옮기기 → move").toBeGreaterThan(0);
  expect(sent.filter((o) => o.단계 === "규칙" && o.path === "/기타").length, "모르는 주소 → 기타").toBeGreaterThan(0);
});

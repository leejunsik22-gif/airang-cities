/* 196: 통계로 나가는 내용 확인 (2026-12-03, 클로드 — 3AI 검수 HYO-001 Q4 보완, 대표 결정 '학원 번호 통계 빼기')
   통계 함수(window.goatcounter.count)를 가짜로 바꿔, 앱이 보내려는 값을 모두 모은 뒤 검사한다. 가상 자료만, 실제 통계 서버로는 아무것도 보내지 않음. */
const { test, expect } = require("@playwright/test");
const fs = require("fs"), path = require("path");
const KIDS = JSON.stringify([{ id: "kTESTabc", name: "가상아이별명", code: "", grade: 3, gy: 2026, color: 0, al: [1, 5], acas: [{ id: "A777", n: "가상학원" }] }]);
const GU = ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"];
test("196 통계로 나가는 값: 아이 번호·별명·학원 번호·검색어·옮기기 코드 0건 (5개 구)", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  test.setTimeout(240000);
  await page.route(/gc\.zgo|goatcounter|raw\.github|fonts\./, (r) => r.abort());
  await page.addInitScript(() => { window.__gc = []; window.goatcounter = { count: (o) => window.__gc.push(o) }; });
  const sent = [];
  for (const g of GU) {
    await page.goto(`/${g}/`); await page.waitForLoadState("networkidle");
    await page.evaluate((k) => { localStorage.setItem(NS + "edu.kids", k); localStorage.setItem(NS + "edu.installDone", "1"); localStorage.removeItem(NS + "edu.acaReported"); }, KIDS);
    for (const r of ["home", "kid/kTESTabc", "kid/new", "find/가상검색어", "acas", "my", "move=QUJDREVGR0hJSktMTU5PUFFSU1RVVg"]) {
      await page.goto(`/${g}/?t=${encodeURIComponent(r)}#${r}`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(500);
      const got = await page.evaluate(() => window.__gc.splice(0)); got.forEach((o) => sent.push({ 구: g, 화면: r, ...o }));
    }
  }
  fs.mkdirSync(path.join("test-results"), { recursive: true });
  fs.writeFileSync(path.join("test-results", "privacy196_sent.json"), JSON.stringify(sent, null, 1));
  const txt = JSON.stringify(sent.map((o) => [o.path, o.title]));
  for (const bad of ["kTESTabc", "가상아이별명", "A777", "학원등록", "가상검색어", "QUJDREVG"]) expect(txt, bad).not.toContain(bad);
  expect(sent.length).toBeGreaterThan(10);
});

/* 195: 3AI 검수(HYO-001 클로드 검수 Q2-1) 보완 — 학원 줄 두 줄 규칙(200px 이하) 경계 앞뒤 폭 시험 (2026-12-03, 클로드)
   폭 180·200·201·220·240·259 에서 긴 학원 이름 + '빼기' 버튼이 화면 밖으로 나가지 않는지. 가상 자료만, 통계·외부 글꼴 막음. */
const { test, expect } = require("@playwright/test");
const KO = require("./_kidoff");
const LONG = "가상학원이름이아주길어서두줄이될수도있는수학영어종합학원";
const KIDS = JSON.stringify([{ id: "k1", name: "가상아이", code: "", grade: 2, gy: 2026, color: 0, al: [1], acas: [{ id: "A123", n: LONG }, { id: "A124", n: "가상학원" }] }]);
const GU = ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"];  /* 197: 5개 구 모두(피트 HYO-004 Q1) */
const fs = require("fs");
for (const w of [180, 200, 201, 220, 240, 259]) {
  test.describe(`폭 ${w}`, () => {
    test.use({ viewport: { width: w, height: w * 2 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true });
    test(`폭 ${w}: 아이 화면 가로 넘침 없음·'빼기' 화면 안`, async ({ page }, info) => {
      test.skip(KO.KID_OFF, KO.WHY);
      test.skip(info.project.name !== "폰390", "한 번만");
      await page.route(/goatcounter|gc\.zgo|raw\.github|fonts\./, (r) => r.abort());
      const bad = {};
      for (const g of GU) {
        await page.goto(`/${g}/`); await page.waitForLoadState("networkidle");
        await page.evaluate((k) => { localStorage.setItem(NS + "edu.kids", k); localStorage.setItem(NS + "edu.installDone", "1"); }, KIDS);
        await page.goto(`/${g}/?t=k#kid/k1`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(600);
        const o = await page.evaluate(() => { const W = document.documentElement.clientWidth;
          const bs = [...document.querySelectorAll("#view button")].filter((x) => x.textContent.trim() === "빼기");
          return { 넘침: document.scrollingElement.scrollWidth - W, 빼기수: bs.length, 빼기최대: bs.length ? Math.max(...bs.map((b) => Math.round(b.getBoundingClientRect().right - W))) : null }; });
        fs.mkdirSync("test-results", { recursive: true }); fs.appendFileSync("test-results/overflow197.jsonl", JSON.stringify({ 폭: w, 구: g, ...o }) + "\n");  /* 197: 실제 값 기록 */
        if (o.넘침 > 2 || o.빼기수 < 2 || o.빼기최대 > 1) bad[g] = o;
      }
      expect(bad, JSON.stringify(bad)).toEqual({});
    });
  });
}

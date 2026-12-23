/* 272(08 마케팅실 요청 2026-12-23): 알레르기 경고 — 점심만이 아니라 그날 조식·중식·석식 모두 확인, 같은 이름 음식은 끼니별 번호를 합쳐 확인.
   가상 아이(그림·색만)와 시험 data/ 의 공개 급식 자료만 씀. */
const { test, expect } = require("@playwright/test");
const fs = require("fs"), path = require("path");
const DATA = (g, f) => path.join(__dirname, "..", "..", "data", g, f);
const GCF = require("./_gcfake");
const only = (info) => test.skip(info.project.name !== "폰390", "한 번만");
const GUS = ["yuseong", "djdonggu", "djjunggu", "djseogu", "daedeok"];
const ALN = 19;
const key = (n) => String(n || "").replace(/\(.*?\)/g, "").replace(/[\s*·]/g, "").trim();
const nums = (a) => String(a || "").split(/[.,\s]+/).map(Number).filter((x) => x > 0 && x <= ALN);
/* 시험 쪽 독립 계산: (학교·날짜·번호) → 경고해야 할 음식 이름 묶음 */
function expected(meals) {
  const out = {}; let cases = 0, oldMiss = 0, mergeOnly = 0;
  for (const [code, ms] of Object.entries(meals.schools || {})) {
    const byDay = {}; for (const m of ms) (byDay[m[0]] = byDay[m[0]] || []).push(m);
    for (const [day, list] of Object.entries(byDay)) {
      const uni = new Map(); for (const m of list) for (const [n, a] of m[2] || []) { const k = key(n), s = uni.get(k) || new Set(); nums(a).forEach((x) => s.add(x)); uni.set(k, s); }
      const lunch = list.find((m) => m[1] === "중식") || list[0];
      for (let al = 1; al <= ALN; al++) {
        cases++;
        const want = new Set(); for (const m of list) for (const [n] of m[2] || []) if (uni.get(key(n)).has(al)) want.add(m[1] + "|" + key(n));
        out[`${code}|${day}|${al}`] = [...want].sort();
        const oldHit = (lunch[2] || []).some(([, a]) => nums(a).includes(al));
        if (want.size && !oldHit) oldMiss++;
        for (const m of list) for (const [n, a] of m[2] || []) if (!nums(a).includes(al) && uni.get(key(n)).has(al)) mergeOnly++;
      }
    }
  }
  return { out, cases, oldMiss, mergeOnly };
}
async function setup(page) {
  await GCF.collect(page);
  await page.route(/gc\.zgo\.at\/count\.js/, (r) => r.fulfill({ status: 200, contentType: "text/javascript", body: GCF.BODY }));
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  await page.addInitScript(() => { try { for (const g of ["yuseong", "djdonggu", "djjunggu", "djseogu", "daedeok"]) localStorage.setItem(g + ":edu.installDone", "1"); } catch (e) {} });
}

for (const g of GUS) {
  test(`272 ${g}: 모든 학교·날짜·알레르기 번호에서 앱 계산 = 시험 쪽 독립 계산 (세 끼·번호 합침)`, async ({ page }, info) => {
    only(info); await setup(page);
    const meals = JSON.parse(fs.readFileSync(DATA(g, "meals.json"), "utf8"));
    const E = expected(meals);
    await page.goto(`/${g}/#home`); await page.waitForLoadState("networkidle");
    const got = await page.evaluate(({ meals, ALN }) => {
      const out = {};
      for (const [code, ms] of Object.entries(meals.schools || {})) {
        const byDay = {}; for (const m of ms) (byDay[m[0]] = byDay[m[0]] || []).push(m);
        for (const [day, list] of Object.entries(byDay)) { const mp = dayAlMap(list);
          for (let al = 1; al <= ALN; al++) { const w = new Set(); for (const m of list) for (const [n, a] of m[2] || []) if (alHit(unionA(mp, n, a), [al]).length) w.add(m[1] + "|" + dishKey(n)); out[`${code}|${day}|${al}`] = [...w].sort(); } }
      }
      return out;
    }, { meals, ALN });
    let diff = 0; for (const k of Object.keys(E.out)) if (JSON.stringify(E.out[k]) !== JSON.stringify(got[k])) diff++;
    console.log(`RESULT272 ${g} 학교 ${Object.keys(meals.schools).length} · 경우 ${E.cases} · 어긋남 ${diff} · 옛 코드가 놓친 경우(점심엔 없고 조식·석식에만) ${E.oldMiss} · 번호 합침으로만 걸리는 음식 ${E.mergeOnly}`);
    expect(Object.keys(got).length).toBe(Object.keys(E.out).length);
    expect(diff, "어긋남 0").toBe(0);
  });
}

test("272 화면: 오늘 아침 체크·우리 아이 급식 카드가 조식·석식과 합친 번호까지 경고", async ({ page }, info) => {
  only(info); await setup(page);
  const L = JSON.parse(fs.readFileSync(DATA("yuseong", "latest.json"), "utf8"));
  const SC = L.schools.find((s) => s.code.trim() && s.level === "초등학교") || L.schools.find((s) => s.code.trim());
  await page.goto("/yuseong/#kid/new"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
  await page.locator(".kid-pics button").nth(1).click(); await page.locator(".kid-colors button").nth(1).click();
  await page.fill("#kq", SC.name.replace(/\s/g, "").slice(0, 4)); await page.waitForTimeout(400);
  await page.locator(`button.school[onclick*="pickKidSchool('${SC.code}')"]`).first().click(); await page.waitForTimeout(300);
  await page.locator(`button[onclick="pickGrade(2)"]`).click();
  for (const n of [1, 2]) await page.locator(`button[onclick="pickAl(${n})"]`).click();   /* 난류·우유 */
  await page.locator("button", { hasText: "등록하기" }).click(); await page.waitForTimeout(500);
  await page.goto("/yuseong/#home"); await page.waitForLoadState("networkidle");
  const txt = await page.evaluate((code) => { const t = todayYmd();
    MEALS = { updated_at: t + " 00:00:00", schools: { [code]: [[t, "조식", [["계란말이", "1"], ["식빵", "6"]], "300"], [t, "중식", [["쌀밥", ""], ["배추김치", "9"], ["계란말이", ""]], "600"], [t, "석식", [["우유푸딩", "2"], ["잡채", "5.6"]], "500"]] } };
    render(); return document.querySelector("#view").innerText; }, SC.code);
  expect(txt, "아침 체크: 조식 계란말이").toContain("조식 계란말이");
  expect(txt, "아침 체크: 중식 계란말이(번호 없음이지만 같은 날 조식 번호 1 합침)").toContain("중식 계란말이");
  expect(txt, "아침 체크: 석식 우유푸딩").toContain("석식 우유푸딩");
  expect(txt, "아침 체크: 항목 이름").toMatch(/난류·우유 든 메뉴/);
  expect(txt, "급식 카드: 같은 날 다른 끼니 경고").toMatch(/같은 날 조식: 계란말이 \(난류\) · 석식: 우유푸딩 \(우유\)/);
  expect(txt, "잡채·식빵은 경고 아님").not.toMatch(/든 메뉴:[^\n]*잡채/);
});

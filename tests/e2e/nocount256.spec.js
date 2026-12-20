// 256 v03(피트 P01·P03·P04): 통계 제외 기기 — 상태 기록 무변경 · 주소창에서 nocount 제거 · 화면 표시 · 5개 구 + 입구
const { test, expect } = require("@playwright/test");
const GCF = require("./_gcfake");
const GU = ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"];
const KEYS = ["edu.first", "edu.uDay", "edu.uMon", "edu.lastOpen", "edu.openDay", "edu.openN"];
test.beforeEach(async ({ page }) => {
  await GCF.collect(page);
  await page.route(/gc\.zgo\.at\/count\.js/, (r) => r.fulfill({ status: 200, contentType: "text/javascript", body: GCF.BODY }));
  await page.route(/goatcounter\.com/, (r) => r.abort());
  await page.route(/raw\.githubusercontent\.com/, (r) => r.abort());
});
const sent = (page) => page.evaluate(() => (window.__gc || []).length);
const st = (page) => page.evaluate((ks) => Object.fromEntries(ks.map((k) => [k, Object.keys(localStorage).filter((x) => x === k || x.endsWith(":" + k)).map((x) => localStorage.getItem(x)).join("|")])), KEYS);
async function settle(page) { await page.waitForLoadState("networkidle"); await page.waitForTimeout(1200); }

for (const key of GU) {
  test(`${key}: ?nocount=1 → 보낸 통계 0 · 방문 기록 값 무변경 · 주소창에 nocount 없음 · 표시`, async ({ page }) => {
    await page.goto(`/${key}/?nocount=1#home`);
    await settle(page);
    expect(await sent(page), "보낸 통계").toBe(0);
    const s = await st(page);
    for (const k of KEYS) expect(s[k], `기록 값 ${k} 그대로(빈 값)`).toBe("");
    expect(await page.evaluate(() => location.search), "주소창 nocount 제거").not.toContain("nocount");
    expect(await page.evaluate(() => location.hash), "화면 해시 유지").toBe("#home");
    expect(await page.evaluate(() => localStorage.getItem("hyo.nocount")), "기기 기억").toBe("1");
    await expect(page.locator(".foot").first()).toContainText("방문 통계 제외 중");
    // 다시 열기(주소에 nocount 없이) — 기억으로 계속 제외, 기록 값 무변경
    await page.goto(`/${key}/#acas`); await settle(page);
    expect(await sent(page), "재방문 보낸 통계").toBe(0);
    expect((await st(page))["edu.lastOpen"], "열기 기록 무변경").toBe("");
    // 다시 보이기(visibilitychange) — 열기 기록 무변경
    await page.evaluate(() => document.dispatchEvent(new Event("visibilitychange"))); await page.waitForTimeout(300);
    expect((await st(page))["edu.openN"], "열기 횟수 무변경").toBe("");
  });
}
test("?nocount=0 으로 해제 → 다시 세고 표시 사라짐", async ({ page }) => {
  await page.goto("/yuseong/?nocount=1"); await settle(page);
  await page.goto("/yuseong/?nocount=0"); await settle(page);
  expect(await page.evaluate(() => localStorage.getItem("hyo.nocount")), "기억 해제").toBeNull();
  expect(await page.evaluate(() => location.search), "주소창 nocount 제거").not.toContain("nocount");
  expect(await sent(page), "다시 셈").toBeGreaterThan(0);
  await expect(page.locator(".foot").first()).not.toContainText("방문 통계 제외 중");
});
test("공유·주소 복사 주소에 nocount 없음", async ({ page }) => {
  await page.goto("/djseogu/?nocount=1#home"); await settle(page);
  expect(await page.evaluate(() => siteUrl()), "공유 주소").not.toContain("nocount");
  expect(await page.evaluate(() => location.href), "주소창").not.toContain("nocount");
});
test("입구 ?nocount=1 → 기억 + 주소창 정리", async ({ page }) => {
  await page.goto("/entry/?nocount=1"); await page.waitForLoadState("networkidle");
  expect(await page.evaluate(() => localStorage.getItem("hyo.nocount")), "기억").toBe("1");
  expect(await page.evaluate(() => location.search), "주소창 nocount 제거").not.toContain("nocount");
});

// 243: 불러오는 동안 하단 메뉴에 공개 전 '혜택' 탭이 잠깐 보이던 현상 — 처음부터 숨김
const { test, expect } = require("@playwright/test");
test("243 불러오는 중에도 혜택 탭이 보이지 않음 (5개 구)", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  await page.route(/goatcounter\.com|gc\.zgo\.at|raw\.githubusercontent\.com/, (r) => r.abort());
  for (const g of ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"]) {
    let release; const gate = new Promise((r) => (release = r));
    await page.route(/latest\.json/, async (r) => { await gate; await r.continue(); });
    await page.goto(`/${g}/#home`, { waitUntil: "domcontentloaded" });
    await expect(page.locator('.navi[data-tab="bene"]')).toBeHidden();
    release(); await page.unroute(/latest\.json/);
    await expect(page.locator("#view")).not.toBeEmpty();
    await page.waitForTimeout(800);
    await expect(page.locator('.navi[data-tab="bene"]')).toBeHidden();   /* 운영 자료에서 혜택은 아직 공개 전 */
    await expect(page.locator('.navi[data-tab="home"]')).toBeVisible();
  }
});

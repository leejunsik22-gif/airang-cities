// 301: 홍보용 완성판 메뉴 정리 — 마이 '전체 메뉴'에서 동네 할인·운동 교실·엄마 일자리가 빠지고, 나머지 메뉴는 그대로
const { test, expect } = require("@playwright/test");
const GUS = ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"];

test.beforeEach(async ({ page }) => {
  await page.route(/goatcounter\.com|gc\.zgo\.at|raw\.githubusercontent\.com/, (r) => r.abort());
});

test("301 전체 메뉴: 할인·운동·일자리 칸 없음, 학원·특목 칸 있음 (5개 구)", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  for (const g of GUS) {
    await page.goto(`/${g}/#my`);
    const tiles = page.locator(".mtile");
    await expect(tiles.first()).toBeVisible();
    const names = await tiles.allInnerTexts();
    const all = names.join("|");
    for (const gone of ["동네 할인", "운동 교실", "엄마 일자리"]) expect(all, `${g} ${gone}`).not.toContain(gone);
    for (const keep of ["학원·수강료", "특목·자사고", "학교 일정"]) expect(all, `${g} ${keep}`).toContain(keep);
    const onclicks = await page.locator(".mtile[onclick]").evaluateAll((b) => b.map((x) => x.getAttribute("onclick")));
    for (const o of onclicks) expect(o).not.toMatch(/go\('(deals|sports|jobs)'\)/);
  }
});

test("301 옛 주소(#deals·#sports·#jobs)로 들어와도 화면이 깨지지 않음", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  const errs = []; page.on("pageerror", (e) => errs.push(String(e)));
  for (const r of ["deals", "sports", "jobs"]) {
    await page.goto(`/yuseong/#${r}`);
    await expect(page.locator("#view h1").first()).toBeVisible();
  }
  expect(errs).toEqual([]);
});

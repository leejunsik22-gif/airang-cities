// 242: 입구 머리 칩 = 공개 메뉴 4개(학교 일정·급식·학원·병원) — 입구 제목·설명(235)과 같게
const { test, expect } = require("@playwright/test");
test("242 입구 칩: 학교 일정·급식·학원·병원, 숨긴 메뉴 이름 없음, 가로 밀림 없음", async ({ page }) => {
  await page.route(/goatcounter\.com|gc\.zgo\.at|raw\.githubusercontent\.com/, (r) => r.abort());
  await page.goto("/entry/");
  const t = (await page.locator("#chips").innerText()).replace(/\s+/g, " ");
  for (const w of ["학교 일정", "급식", "학원", "병원"]) expect(t).toContain(w);
  expect(t).not.toMatch(/혜택|도서관|유치원|행사|소아과/);
  const over = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2);
  expect(over).toBe(false);
});

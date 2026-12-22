// 267(2026-12-22): 대표 결정 — 충남·충북 확대 보류. 입구에 공개 예정처럼 보이지 않고, 대전 5개 구와 다른 지역 표시는 그대로인지 확인
const { test, expect } = require("@playwright/test");
const HELD = /충남|충북|충청|청주|천안/;
test.beforeEach(async ({ page }) => { await page.goto("/entry/"); });

test("267 곧 열려요: 충남·충북 없음, 세종 유지", async ({ page }) => {
  await expect(page.locator(".soon .list span")).toHaveText(["세종"]);
  expect(await page.locator("body").innerText()).not.toMatch(HELD);
});
test("267 다른 지역 목록: 충북만 빠지고 11곳 유지", async ({ page }) => {
  await page.locator("#tabs .tab", { hasText: "다른 지역" }).click();
  await expect(page.locator(".other .list span")).toHaveText(["강원", "세종", "전북", "전남", "광주", "경북", "경남", "대구", "울산", "부산", "제주"]);
  expect(await page.locator("body").innerText()).not.toMatch(HELD);
});
test("267 대전 5개 구 카드와 링크 유지", async ({ page }) => {
  const hrefs = await page.locator("#groups a.city").evaluateAll(a => a.map(x => x.getAttribute("href")).sort());
  expect(hrefs).toEqual(["/daedeok/", "/djdonggu/", "/djjunggu/", "/djseogu/", "/yuseong/"]);
});

// 308: 대전 체육센터(센터 안내만) — 공식 보정표에서 만든 sports.json(가상 공개 상태)으로 화면 확인. 전화는 공식 번호만, 출처·확인일 표시, 큰 글자 넘침 없음
const { test, expect } = require("@playwright/test");
const fs = require("fs"), path = require("path");
test.use({ serviceWorkers: "block" });
const fx = (c) => fs.readFileSync(path.join(__dirname, "..", "fixtures", "sports308", c, "sports.json"), "utf8");
async function open(page, gu, c) {
  await page.route(/goatcounter\.com|gc\.zgo\.at|raw\.githubusercontent\.com|map\.naver\.com/, (r) => r.abort());
  await page.route(/\/_status\.json/, async (r) => { const res = await r.fetch(); const j = await res.json(); j.files = j.files || {}; j.files["sports.json"] = Object.assign({}, j.files["sports.json"], { published: true, verify_status: "확인 완료", official_verify: "확인 완료" }); r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(j) }); });
  await page.route(/\/sports\.json/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: fx(c) }));
  await page.goto(`/${gu}/#sports`);
}
test.describe("308 체육센터", () => {
  test.beforeEach(({}, info) => test.skip(info.project.name !== "폰390", "한 번만"));
  test("서구: 공식 확인 7곳, 서구국민체육센터 전화는 공식 번호(042-583-8486)", async ({ page }) => {
    await open(page, "djseogu", "대전서구");
    await expect(page.locator("#view")).toContainText("공공 체육센터 7곳", { timeout: 15000 });
    await expect(page.locator("#view")).toContainText("서구국민체육센터");
    await expect(page.locator('a[href="tel:042-583-8486"]')).toHaveCount(1);
    expect(await page.locator('a[href="tel:042-5838-8486"]').count()).toBe(0);
    await expect(page.locator("#view")).not.toContainText("백운체육관");   // 공식 출처끼리 주소가 달라 보류
    await expect(page.locator("#view")).toContainText("출처:");
    await expect(page.locator("#view")).not.toContainText("강좌 정보를 불러오는 중");
  });
  test("대덕구: 공식 파일에 전화 없음 → 전화 단추 0, 안내 문구", async ({ page }) => {
    await open(page, "daedeok", "대덕");
    await expect(page.locator("#view")).toContainText("공공 체육센터 7곳", { timeout: 15000 });
    expect(await page.locator('#view a[href^="tel:"]').count()).toBe(0);
    await expect(page.locator("#view")).toContainText("전화는 공식 확인 뒤 넣어요");
    await expect(page.locator("#view")).toContainText("대덕구청소년어울림센터");
  });
  test("중구: 한밭수영장 공식 전화(042-724-3300), 공단의 옛 번호 없음", async ({ page }) => {
    await open(page, "djjunggu", "대전중구");
    await expect(page.locator('a[href="tel:042-724-3300"]')).toHaveCount(1, { timeout: 15000 });
    expect(await page.locator('a[href="tel:042-610-4941"]').count()).toBe(0);
  });
  /* 308 v02: 동구·유성구 구청·운영기관 공식 자료 대조 추가 */
  test("동구: 공식 확인 4곳, 동구국민체육센터는 공식 전화(042-624-6400), 인동은 전화 숨김, 동구생활체육관 보류", async ({ page }) => {
    await open(page, "djdonggu", "대전동구");
    await expect(page.locator("#view")).toContainText("공공 체육센터 4곳", { timeout: 15000 });
    await expect(page.locator('a[href="tel:042-624-6400"]')).toHaveCount(1);
    expect(await page.locator('a[href="tel:04287973913"]').count()).toBe(0);
    expect(await page.locator('a[href="tel:042-285-2311"]').count()).toBe(0);
    await expect(page.locator("#view")).toContainText("인동국민체육센터");
    await expect(page.locator("#view")).not.toContainText("동구생활체육관");
  });
  test("유성구: 공식 확인 4곳, 진잠 공식 전화(042-542-5570), 반다비(주소 출처 다름) 보류", async ({ page }) => {
    await open(page, "yuseong", "유성");
    await expect(page.locator("#view")).toContainText("공공 체육센터 4곳", { timeout: 15000 });
    await expect(page.locator('a[href="tel:042-542-5570"]')).toHaveCount(1);
    await expect(page.locator("#view")).toContainText("구즉국민체육센터");
    await expect(page.locator("#view")).not.toContainText("반다비");
    await expect(page.locator("#view")).not.toContainText("월드컵경기장수영장");
  });
});
for (const z of [2, 3]) test(`308 체육센터 글자 ${z * 100}% 넘침 없음`, async ({ browser }, info) => {
  test.skip(info.project.name !== "폰390", "폭을 직접 정하는 시험 — 폰390에서 한 번만");
  const ctx = await browser.newContext({ baseURL: info.project.use.baseURL, viewport: { width: Math.round(412 / z), height: Math.round(915 / z) }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, locale: "ko-KR", serviceWorkers: "block" });
  const p = await ctx.newPage(); await open(p, "djseogu", "대전서구");
  await expect(p.locator("#view")).toContainText("공공 체육센터", { timeout: 15000 });
  const r = await p.evaluate(() => ({ vw: document.documentElement.clientWidth, sw: document.documentElement.scrollWidth }));
  expect(r.sw).toBeLessThanOrEqual(r.vw + 1);
  await ctx.close();
});

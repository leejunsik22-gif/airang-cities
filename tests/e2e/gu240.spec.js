// 240: 지역 설정 화면 '구 바꾸기' — 5개 구 이동·복귀, 저장 정보(구마다 따로) 보존, 큰 글자(200·300%)
const { test, expect } = require("@playwright/test");
const GUS = ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"];
const NAMES = { djdonggu: "동구", djjunggu: "중구", djseogu: "서구", yuseong: "유성구", daedeok: "대덕구" };

test.beforeEach(async ({ page }) => {
  await page.route(/goatcounter\.com|gc\.zgo\.at|raw\.githubusercontent\.com/, (r) => r.abort());
});

test("240 구 바꾸기: 5개 구 모두 — 지금 구 1개(누를 수 없음) + 다른 구 4개(같은 주소 안 /구/)", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  for (const g of GUS) {
    await page.goto(`/${g}/#region`);
    const box = page.locator("#city-pick");
    await expect(box).toBeVisible();
    const cur = box.locator("button[aria-current=true]");
    await expect(cur).toHaveCount(1);
    await expect(cur).toBeDisabled();
    await expect(cur).toContainText(NAMES[g]);
    const hrefs = await box.locator("a").evaluateAll((as) => as.map((a) => [a.getAttribute("href"), a.getAttribute("target")]));
    expect(hrefs.length).toBe(4);
    for (const [h, t] of hrefs) { expect(h).toMatch(/^\/(djdonggu|djjunggu|djseogu|yuseong|daedeok)\/$/); expect(h).not.toBe(`/${g}/`); expect(t).toBeNull(); }
  }
});

test("240 구 바꾸기: 서구→유성구→서구 이동, 별표·관심 지역은 구마다 그대로(섞이지 않음)", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  await page.goto("/djseogu/#home");
  /* 가상 자료: 서구 별표 1개, 관심 지역 */
  await page.evaluate(() => { localStorage.setItem("djseogu:edu.favs", JSON.stringify(["가상학원A"])); localStorage.setItem("djseogu:edu.region", JSON.stringify({ gu: "", dong: "가상동" })); });
  const before = await page.evaluate(() => Object.fromEntries(Object.keys(localStorage).sort().map((k) => [k, localStorage.getItem(k)])));
  await page.goto("/djseogu/#region");
  await page.locator("#city-pick a", { hasText: "유성구" }).click();
  await page.waitForURL(/\/yuseong\//);
  await expect(page.locator("#view")).not.toBeEmpty();
  expect(await page.evaluate(() => document.title)).toContain("유성");
  /* 유성구에는 서구 별표가 보이지 않아야 함(저장 칸이 다름) */
  expect(await page.evaluate(() => localStorage.getItem("yuseong:edu.favs"))).toBeNull();
  await page.evaluate(() => localStorage.setItem("yuseong:edu.favs", JSON.stringify(["가상학원B"])));
  await page.goto("/yuseong/#region");
  await page.locator("#city-pick a", { hasText: /^서구$/ }).click();
  await page.waitForURL(/\/djseogu\//);
  const after = await page.evaluate(() => Object.fromEntries(Object.keys(localStorage).sort().map((k) => [k, localStorage.getItem(k)])));
  for (const [k, v] of Object.entries(before)) if (k.startsWith("djseogu:")) expect(after[k], k).toBe(v);
  expect(after["yuseong:edu.favs"]).toBe(JSON.stringify(["가상학원B"]));
  expect(after["djseogu:edu.favs"]).toBe(JSON.stringify(["가상학원A"]));
});

for (const scale of [2, 3]) {
  test(`240 구 바꾸기 글자 ${scale * 100}%: 가로 밀림·버튼 글자 잘림 없음 (5개 구)`, async ({ page }, info) => {
    test.skip(info.project.name !== "폰390", "한 번만");
    const problems = [];
    for (const g of GUS) {
      await page.goto(`/${g}/?t=${scale}#region`);
      await expect(page.locator("#city-pick")).toBeVisible();
      await page.evaluate((z) => { const els = [...document.querySelectorAll("body *")], px = els.map((e) => parseFloat(getComputedStyle(e).fontSize)); els.forEach((e, i) => { e.style.fontSize = px[i] * z + "px"; }); }, scale);
      const r = await page.evaluate(() => {
        const out = [], de = document.documentElement;
        if (de.scrollWidth > de.clientWidth + 2) out.push(`가로 밀림 ${de.scrollWidth}>${de.clientWidth}`);
        for (const el of document.querySelectorAll("#city-pick a, #city-pick button, #city-pick h2")) {
          if (el.scrollWidth > el.clientWidth + 2) out.push(`잘림: ${el.innerText.trim().slice(0, 12)}`);
          const b = el.getBoundingClientRect(); if (b.right > de.clientWidth + 2) out.push(`화면 밖: ${el.innerText.trim().slice(0, 12)}`);
        }
        return out;
      });
      r.forEach((x) => problems.push(`${g}: ${x}`));
    }
    expect(problems).toEqual([]);
  });
}

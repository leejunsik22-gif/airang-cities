/* 192: 출처 안내에 공개 보류 자료(유치원 알리미·국립중앙의료원·도서관 정보나루 등) 이름을 쓰지 않는다 (2026-12-01, 클로드)
   입구 · 5개 구 '효숲 소개' 출처 문장 · 5개 구 검색 안내 첫 페이지 꼬리말. 가상 자료만, 통계·외부 글꼴 막음. */
const { test, expect } = require("@playwright/test");
const GU = ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"];
const HELD = ["유치원 알리미", "국립중앙의료원", "도서관 정보나루", "KOPIS", "복지로"];
const block = (page) => page.route(/goatcounter|gc\.zgo|raw\.github|fonts\./, (r) => r.abort());

test("192 입구: 출처는 나이스 교육정보 개방포털만", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  await block(page);
  await page.goto("/entry/");
  const foot = await page.locator(".foot").last().innerText();
  expect(foot).toContain("나이스 교육정보 개방포털");
  for (const h of HELD) expect(foot, h).not.toContain(h);
});

test("192 효숲 소개: 출처 문장에 공개 보류 자료 이름 없음 (5개 구)", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  await block(page);
  for (const g of GU) {
    await page.goto(`/${g}/#about`);
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(400);
    const t = await page.locator("#view").innerText();
    expect(t, g).toContain("나이스 교육정보 개방포털(학교 기본정보·학사일정·학원·교습소)");
    for (const h of HELD) expect(t, `${g} ${h}`).not.toContain(h);
  }
});

test("192 검색 안내 첫 페이지 꼬리말 (5개 구)", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  await block(page);
  for (const g of GU) {
    const r = await page.goto(`/${g}/guide/`);
    test.skip(!r || r.status() === 404, "시험 서버에 검색 안내 페이지 없음");
    const foot = await page.locator("footer").innerText();
    for (const h of HELD) expect(foot, `${g} ${h}`).not.toContain(h);
  }
});

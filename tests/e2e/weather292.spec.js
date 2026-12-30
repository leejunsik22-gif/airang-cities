// 292: 날씨 날짜 검사 — 날짜가 없거나 한국 날짜 오늘이 아니면 '오늘 날씨'로 안 보임(직전 판 남아 있을 때), 미세먼지·초미세 등급 서로 대신 안 함
const { test, expect } = require("@playwright/test");
test.beforeEach(({}, info) => test.skip(info.project.name !== "폰390", "한 번만"));
test("292 wxIsToday: 오늘(한국 날짜)만 참, 어제·날짜 없음·형식 오류는 거짓", async ({ page }) => {
  await page.goto("/yuseong/#home"); await page.waitForLoadState("networkidle");
  const r = await page.evaluate(() => {
    const k = kstDay(new Date()); const t = `${k.getFullYear()}-${String(k.getMonth() + 1).padStart(2, "0")}-${String(k.getDate()).padStart(2, "0")}`;
    const y = new Date(k.getTime() - 86400000); const ys = `${y.getFullYear()}-${String(y.getMonth() + 1).padStart(2, "0")}-${String(y.getDate()).padStart(2, "0")}`;
    return [wxIsToday({ date: t }), wxIsToday({ date: ys }), wxIsToday({}), wxIsToday({ date: "2026/12/26" }), wxIsToday(null)];
  });
  expect(r).toEqual([true, false, false, false, false]);
});
test("315 화면: 날씨 보류 풂(HOLD_FILES 에 날씨 없음) · 미세먼지는 계속 숨김(AIR_ON=false)", async ({ page }) => {
  await page.goto("/yuseong/#home"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(800);
  expect(await page.evaluate(() => typeof HOLD_FILES === "object" && !HOLD_FILES["weather.json"] && AIR_ON === false)).toBe(true);
  const html = await page.evaluate(() => { WEATHER = { date: "x", now: { lo: -4, hi: 6, sky: "흐림", icon: "☁️", pop: 30 }, air: { pm10: "나쁨", pm25: "나쁨" }, base: "2026-12-30 08:00" }; return wxBlock(WEATHER.now); });
  expect(html).toContain("최저 -4°"); expect(html).not.toContain("미세먼지"); expect(html).not.toContain("초미세");   /* 미세먼지 등급·마스크 안내 안 보임 */
});

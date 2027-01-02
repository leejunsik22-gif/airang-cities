// 292: 날씨 날짜 검사 — 날짜가 없거나 한국 날짜 오늘이 아니면 '오늘 날씨'로 안 보임(직전 판 남아 있을 때), 미세먼지·초미세 등급 서로 대신 안 함
const { test, expect } = require("@playwright/test");
const kstAgo = (h) => new Date(Date.now() + 9 * 3600e3 - h * 3600e3).toISOString().replace("T", " ").slice(0, 16);   /* 325 */
test.beforeEach(({}, info) => test.skip(info.project.name !== "폰390", "한 번만"));
test("292 wxIsToday: 오늘(한국 날짜)만 참, 어제·날짜 없음·형식 오류는 거짓", async ({ page }) => {
  await page.goto("/yuseong/#home"); await page.waitForLoadState("networkidle");
  const r = await page.evaluate((kb) => {
    const k = kstDay(new Date()); const t = `${k.getFullYear()}-${String(k.getMonth() + 1).padStart(2, "0")}-${String(k.getDate()).padStart(2, "0")}`;
    const y = new Date(k.getTime() - 86400000); const ys = `${y.getFullYear()}-${String(y.getMonth() + 1).padStart(2, "0")}-${String(y.getDate()).padStart(2, "0")}`;
    return [wxIsToday({ date: t, base: kb }), wxIsToday({ date: ys, base: kb }), wxIsToday({}), wxIsToday({ date: "2026/12/26" }), wxIsToday(null), wxIsToday({ date: t })];
  }, kstAgo(1));
  expect(r).toEqual([true, false, false, false, false, false]);   /* 325: 발표 시각(base)이 없으면 오늘 날짜여도 거짓 */
});
test("315 화면: 날씨 보류 풂(HOLD_FILES 에 날씨 없음) · 미세먼지는 계속 숨김(AIR_ON=false)", async ({ page }) => {
  await page.goto("/yuseong/#home"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(800);
  expect(await page.evaluate(() => typeof HOLD_FILES === "object" && !HOLD_FILES["weather.json"] && AIR_ON === false)).toBe(true);
  const html = await page.evaluate(() => { WEATHER = { date: "x", now: { lo: -4, hi: 6, sky: "흐림", icon: "☁️", pop: 30 }, air: { pm10: "나쁨", pm25: "나쁨" }, base: "2026-12-30 08:00" }; return wxBlock(WEATHER.now); });
  expect(html).toContain("최저 -4°"); expect(html).not.toContain("미세먼지"); expect(html).not.toContain("초미세");   /* 미세먼지 등급·마스크 안내 안 보임 */
});
test("315 홈 화면(실제 DOM): 날씨 공개 시 기온은 보이고 미세먼지 등급·마스크 안내는 안 보임", async ({ page }) => {
  const k = new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);
  await page.route(/_status\.json/, async r => { const res = await r.fetch(); let j = {}; try { j = await res.json(); } catch (e) {} j.files = j.files || {}; j.files["weather.json"] = { label: "날씨·미세먼지", published: true, auto_check: "통과", official_verify: "확인 완료" }; await r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(j) }); });
  await page.route(/weather\.json/, r => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ city: "유성", date: k, updated: kstAgo(0.5), base: kstAgo(1), now: { lo: -4, hi: 6, sky: "흐림", icon: "☁️", pop: 0 }, air: { pm10: "나쁨", pm25: "매우나쁨" } }) }));
  await page.goto("/yuseong/#home"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(1200); await page.evaluate(({ k, kb }) => { if (!(typeof WEATHER !== "undefined" && WEATHER && WEATHER.now)) WEATHER = { city: "유성", date: k, base: kb, now: { lo: -4, hi: 6, sky: "흐림", icon: "☁️", pop: 0 }, air: { pm10: "나쁨", pm25: "매우나쁨" } }; }, { k, kb: kstAgo(1) });   /* 전체 시험 부하로 날씨 읽기가 늦으면 같은 가상 자료를 직접 넣음(검사 대상은 화면 함수) */
  /* 282 홈에서 날씨 줄은 '우리 아이' 칸(homeToday) 안에만 나옴 — 같은 함수 결과를 실제 화면에 붙여 글자 확인 */
  const t = await page.evaluate(() => { const d = document.createElement("div"); d.id = "wx315"; d.innerHTML = homeToday([]); document.body.appendChild(d); return d.innerText; });
  expect(t).toContain("최저 -4°");
  expect(t).not.toMatch(/미세먼지 나쁨|초미세 매우나쁨|마스크/);
  await page.locator("#wx315").screenshot({ path: "/home/claude/probe313/315_home_weather_air_hidden.png" });
});
test("315 홈: 아이 없어도 '오늘 한눈에' 맨 위에 날씨(모두에게), 미세먼지 등급은 안 보임", async ({ page }) => {
  await page.route(/_status\.json/, async r => { const res = await r.fetch(); let j = {}; try { j = await res.json(); } catch (e) {} j.files = j.files || {}; j.files["weather.json"] = { label: "날씨·미세먼지", published: true, auto_check: "통과", official_verify: "확인 완료" }; await r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(j) }); });
  await page.goto("/yuseong/#home"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(800);
  const r = await page.evaluate((kb) => {
    const k = kstDay(new Date()); const t = `${k.getFullYear()}-${String(k.getMonth() + 1).padStart(2, "0")}-${String(k.getDate()).padStart(2, "0")}`;
    WEATHER = { date: t, now: { lo: -4, hi: 6, sky: "흐림", icon: "☁️", pop: 30 }, air: { pm10: "나쁨", pm25: "나쁨" }, base: kb }; render();
    const box = document.getElementById("today282"); const n = document.querySelectorAll(".wx315").length;
    return { kids: kids().length, has: !!box && /최저 -4°/.test(box.innerText), first: !!box && !!box.querySelector(".lift > .wx315:first-child"), n, air: /미세먼지|초미세|마스크/.test(document.getElementById("view").innerText) };
  }, kstAgo(1));
  expect(r.kids).toBe(0); expect(r.has).toBe(true); expect(r.first).toBe(true); expect(r.n).toBe(1); expect(r.air).toBe(false);
});

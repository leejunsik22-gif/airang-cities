// 287 v2 검문 상태 허용 목록(피트 P1-01~04): 확인된 공개(published === true)만 연다. 실제 장애 상황에서 화면과 자료 요청까지 확인 — 가상, 외부 접속 없음
const { test, expect } = require("@playwright/test");
test.use({ serviceWorkers: "block" });
const GATED = ["latest.json", "academies.json", "kinder.json", "libs.json", "books.json", "meals.json", "hospitals.json", "benefits.json", "events.json", "weather.json"];
async function setup(page, statusBody, statusCode = 200) {
  const reqs = []; let n = 0;
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  await page.route(/_status\.json(\?.*)?$/, (r) => { n++; return statusCode === 200 ? r.fulfill({ status: 200, contentType: "application/json", body: statusBody }) : r.fulfill({ status: statusCode, body: "down" }); });
  page.on("request", (q) => { const m = q.url().match(/\/([a-z]+\.json)(\?|$)/); if (m && m[1] !== "_status.json" && m[1] !== "manifest.json") reqs.push(m[1]); });
  return { reqs, count: () => n };
}
async function seedSaved(page) {   /* 휴대폰 저장본(예전 공개 때 저장된 자료)을 미리 넣어 둠 */
  await page.addInitScript(() => { try {
    localStorage.setItem("yuseong:edu.events", JSON.stringify({ items: [{ title: "가상저장행사" }] }));
  } catch (e) {} });
}
for (const [name, body, code] of [["503", "", 503], ["빈 응답", "", 200], ["형식 오류", "{not json", 200], ["files 없음", JSON.stringify({ city: "yuseong" }), 200], ["files 빈 객체", JSON.stringify({ files: {} }), 200]]) {
  test(`287 v2 ${name}: 보류 대상 자료 요청 0 · 모든 대상 닫힘(확인 중)`, async ({ page }) => {
    const s = await setup(page, body, code);
    await page.goto("/yuseong/?t=g287" + encodeURIComponent(name)); await page.waitForLoadState("networkidle"); await page.waitForTimeout(code === 503 || name === "형식 오류" || name === "빈 응답" ? 5500 : 800);
    const r = await page.evaluate((g) => g.map(f => [f, allowed(f)]), GATED);
    for (const [f, a] of r) expect(a, f + " 닫혀야").toBe(false);
    expect(await page.evaluate(() => gated("library") !== null && gated("hosp") !== null && gated("bene") !== null && gated("schools") !== null)).toBe(true);
    expect(s.reqs.filter(f => GATED.includes(f)), "보류 대상 자료를 요청하지 않음").toEqual([]);
    if (code === 503) expect(s.count(), "원본 다시 묻기(3번 × 원본·앱 서버)").toBeGreaterThanOrEqual(3);
  });
}
test("287 v2 목록에 없는 자료·published 가 true 가 아닌 자료는 닫힘, true 만 열림", async ({ page }) => {
  const body = JSON.stringify({ files: { "latest.json": { published: true }, "libs.json": { published: "true" }, "hospitals.json": { published: 1 }, "benefits.json": {} } });
  const s = await setup(page, body);
  await page.goto("/yuseong/?t=g287f"); await page.waitForLoadState("networkidle");
  const r = await page.evaluate(() => ({ latest: allowed("latest.json"), libs: allowed("libs.json"), hosp: allowed("hospitals.json"), bene: allowed("benefits.json"), kinder: allowed("kinder.json") }));
  expect(r).toEqual({ latest: true, libs: false, hosp: false, bene: false, kinder: false });
  expect(s.reqs).toContain("latest.json"); expect(s.reqs).not.toContain("libs.json");
});
test("287 v2 상세 경로 직접 열기(#library·#hosp·#acas·#kinders) — 검문 실패 시 자료 요청 없이 '준비 중'", async ({ page }) => {
  const s = await setup(page, "", 503);
  for (const h of ["library", "hosp", "acas", "kinders"]) { await page.goto(`/yuseong/?t=g287d${h}#${h}`); await page.waitForLoadState("networkidle"); }
  await page.waitForTimeout(5500);
  expect(s.reqs.filter(f => GATED.includes(f))).toEqual([]);
});
test("287 v2 휴대폰 저장본 우회 막음: 검문 실패 시 저장된 행사 자료를 쓰지 않음", async ({ page }) => {
  await setup(page, "", 503); await seedSaved(page);
  await page.goto("/yuseong/?t=g287s"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(5500);
  expect(await page.evaluate(() => localStorage.getItem("yuseong:edu.events")), "저장본은 그대로 있음(지우지 않음)").toContain("가상저장행사");
  expect(await page.evaluate(() => (typeof EVENTS === "undefined" || EVENTS === null)), "그래도 쓰지 않음").toBe(true);
  expect(await page.locator("#view").innerText()).not.toContain("가상저장행사");
});
test("287 v2 서비스워커: _status.json 은 저장본 없이 네트워크만", async () => {
  const src = require("fs").readFileSync(require("path").join(__dirname, "../../app/sw.js"), "utf8");
  expect(src).toMatch(/_status\.json"\)\) \{ e\.respondWith\(fetch\(e\.request, \{ cache: "no-store" \}\)\)/);
});

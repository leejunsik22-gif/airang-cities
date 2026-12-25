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
/* 287 v3 오프라인 예외(피트 나안 조건): 학교 일정만, 72시간 안 공개 확인 기록이 있을 때만, 끊김·마지막 확인 시각·변경 미반영 안내 */
async function openOnlineThenOffline(page, context, gateLiveOverride) {
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  await page.goto("/yuseong/?t=g287o"); await page.waitForLoadState("networkidle");
  if (gateLiveOverride) await page.evaluate((v) => localStorage.setItem("yuseong:edu.gateLive", JSON.stringify(v)), gateLiveOverride);
  const reqs = []; page.on("request", (q) => { const m = q.url().match(/\/([a-z]+\.json)(\?|$)/); if (m) reqs.push(m[1]); });
  await context.setOffline(true);
  await page.reload().catch(() => {}); await page.waitForTimeout(6000);
  return reqs;
}
test.describe("287 v3 오프라인(서비스워커 허용)", () => {
  test.use({ serviceWorkers: "allow" });
  test("72시간 안 공개 확인 → 학교 일정 저장본 + 안내 띠, 다른 보류 대상은 닫힘", async ({ page, context }) => {
    await openOnlineThenOffline(page, context);
    await expect(page.locator("#off287")).toContainText("인터넷 연결이 끊겼어요");
    await expect(page.locator("#off287")).toContainText("임시휴업·일정 변경이 반영되지 않았을 수 있어요");
    expect(await page.evaluate(() => [allowed("latest.json"), allowed("hospitals.json"), allowed("meals.json"), allowed("benefits.json"), allowed("libs.json")])).toEqual([true, false, false, false, false]);
    await context.setOffline(false);
  });
  test("마지막 공개 확인이 72시간 넘음 → 학교 일정도 안 보여 줌", async ({ page, context }) => {
    await openOnlineThenOffline(page, context, { at: Date.now() - 73 * 3600e3, latest: true });
    await expect(page.locator("#off287")).toHaveCount(0);
    expect(await page.evaluate(() => allowed("latest.json"))).toBe(false);
    await context.setOffline(false);
  });
  test("마지막 확인 때 학교 일정이 보류였음 → 저장본도 차단", async ({ page, context }) => {
    await openOnlineThenOffline(page, context, { at: Date.now() - 3600e3, latest: false });
    expect(await page.evaluate(() => allowed("latest.json"))).toBe(false);
    await expect(page.locator("#off287")).toHaveCount(0);
    await context.setOffline(false);
  });
});
test("287 v3 인터넷은 되는데 검문만 503 → 오프라인 예외 적용 안 함(학교 일정도 닫힘)", async ({ page }) => {
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  await page.addInitScript(() => localStorage.setItem("yuseong:edu.gateLive", JSON.stringify({ at: Date.now(), latest: true })));
  await page.route(/_status\.json(\?.*)?$/, (r) => r.fulfill({ status: 503, body: "down" }));
  await page.goto("/yuseong/?t=g287p"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(5500);
  expect(await page.evaluate(() => [allowed("latest.json"), OFFLINE_AT])).toEqual([false, 0]);
});
test("287 v4 열린 화면에서 공개 → 보류로 바뀌면, 화면으로 돌아올 때 다시 읽고 새로고침해 숨김", async ({ page }) => {
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  const ST = JSON.parse(require("fs").readFileSync(require("path").join(__dirname, "../../data/yuseong/_status.json"), "utf8")).files;
  let held = false;
  await page.route(/_status\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ files: { ...ST, "libs.json": { published: !held } } }) }));
  await page.goto("/yuseong/?t=g287v4#library"); await page.waitForLoadState("networkidle");
  expect(await page.evaluate(() => allowed("libs.json"))).toBe(true);
  held = true;
  const nav = page.waitForEvent("framenavigated");
  await page.evaluate(() => { Object.defineProperty(document, "visibilityState", { value: "visible", configurable: true }); document.dispatchEvent(new Event("visibilitychange")); });
  await nav; await page.waitForLoadState("networkidle");
  expect(await page.evaluate(() => allowed("libs.json")), "새로고침 뒤 닫힘").toBe(false);
});
test.describe("287 v5 오프라인 예외 만료(피트 v4 지적)", () => {
  test.use({ serviceWorkers: "allow" });
  test("화면을 닫지 않고 72시간이 지나면 학교 일정 저장본도 닫힘", async ({ page, context }) => {
    await openOnlineThenOffline(page, context);
    expect(await page.evaluate(() => allowed("latest.json"))).toBe(true);
    await page.evaluate(() => { OFFLINE_AT = Date.now() - 73 * 3600e3; });
    expect(await page.evaluate(() => allowed("latest.json")), "쓸 때 다시 확인").toBe(false);
    await context.setOffline(false);
  });
  test("온라인 복귀 뒤 검문 서버 503 → 오프라인 예외 지워지고 학교 일정도 닫힘", async ({ page, context }) => {
    await openOnlineThenOffline(page, context);
    expect(await page.evaluate(() => allowed("latest.json"))).toBe(true);
    await context.route(/_status\.json(\?.*)?$/, (r) => r.fulfill({ status: 503, body: "down" }));   /* 서비스워커 요청도 막도록 context 에 */
    const nav = page.waitForEvent("framenavigated");   /* 인터넷이 돌아오면 앱이 스스로 새로고침해 다시 확인 */
    await context.setOffline(false);
    await nav; await page.waitForLoadState("networkidle"); await page.waitForTimeout(5500);
    expect(await page.evaluate(() => [OFFLINE_AT, allowed("latest.json")])).toEqual([0, false]);
  });
});
test.describe("287 v6 만료 뒤 이미 불러온 학교 일정도 차단(피트 v5 지적)", () => {
  test.use({ serviceWorkers: "allow" });
  for (const h of ["home", "schools", "find/초등", "school/__first__"]) {
    test(`인터넷 끊김 상태에서 72시간 경과 → #${h.split("/")[0]} 로 옮겨도 학교 자료 안 보임`, async ({ page, context }) => {
      await openOnlineThenOffline(page, context);
      expect(await page.evaluate(() => [DATA_OFFLINE, !!DATA])).toEqual([true, true]);
      const first = await page.evaluate(() => (DATA.schools || DATA.items || [])[0]);
      const code = first && (first.code || first.sc || first.id);
      const name = first && (first.name || first.nm || "");
      await page.evaluate(() => { OFFLINE_AT = Date.now() - 73 * 3600e3; });
      await page.evaluate((hh) => { location.hash = hh; }, h.replace("__first__", code || "x"));
      await page.waitForTimeout(400);
      expect(await page.evaluate(() => DATA), "메모리 속 학교 자료도 비움").toBeNull();
      await expect(page.locator("#view")).toContainText("72시간");
      if (name) expect(await page.locator("#view").innerText()).not.toContain(name);
      await context.setOffline(false);
    });
  }
});

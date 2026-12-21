// 256 v04(피트 1a2e1b 256-R1·R2): 이미 열린 화면에도 제외 켜기/끄기 적용 · 제외 중 처음 연 기기의 해제 뒤 첫 집계는 '새로' · 기존 사용자는 그대로 · 저장 막힘은 이 페이지만
const { test, expect } = require("@playwright/test");
const GCF = require("./_gcfake");
async function setup(ctx) {
  await ctx.route(/gc\.zgo\.at\/count\.js/, (r) => r.fulfill({ status: 200, contentType: "text/javascript", body: GCF.BODY }));
  await ctx.route(/goatcounter\.com/, (r) => r.abort());
  await ctx.route(/raw\.githubusercontent\.com/, (r) => r.abort());
}
const sent = (page) => page.evaluate(() => (window.__gc || []).map((o) => o.path));
async function settle(page) { await page.waitForLoadState("networkidle"); await page.waitForTimeout(1000); }

test("R1 이미 열린 구 화면: 다른 탭에서 제외를 켜면 다음 화면 이동부터 안 보냄·표시 생김", async ({ context }) => {
  await setup(context);
  const a = await context.newPage(); await GCF.collect(a);
  await a.goto("/yuseong/#home"); await settle(a);
  const n0 = (await sent(a)).length; expect(n0, "처음엔 보냄").toBeGreaterThan(0);
  const b = await context.newPage(); await b.goto("/yuseong/?nocount=1"); await settle(b);
  await a.evaluate(() => { location.hash = "#acas"; }); await a.waitForTimeout(800);
  expect((await sent(a)).length, "켠 뒤 이미 열린 화면은 더 안 보냄").toBe(n0);
  await a.evaluate(() => { location.hash = "#home"; }); await a.waitForTimeout(500);
  await expect(a.locator(".foot", { hasText: "방문 통계 제외 중" }).first(), "표시").toBeVisible();
});
test("R1 이미 열린 구 화면: 다른 탭에서 제외를 끄면 다시 보냄·표시 사라짐", async ({ context }) => {
  await setup(context);
  const a = await context.newPage(); await GCF.collect(a);
  await a.goto("/yuseong/?nocount=1#home"); await settle(a);
  expect((await sent(a)).length, "제외 중 0").toBe(0);
  const b = await context.newPage(); await b.goto("/yuseong/?nocount=0"); await settle(b);
  await a.evaluate(() => { location.hash = "#acas"; }); await a.waitForTimeout(800);
  expect((await sent(a)).length, "끈 뒤 다시 보냄").toBeGreaterThan(0);
  await expect(a.locator(".foot").first()).not.toContainText("방문 통계 제외 중");
});
test("R2 제외 중 처음 연 기기 → 해제 뒤 첫 집계는 '방문-새로'", async ({ page }) => {
  await setup(page.context()); await GCF.collect(page);
  await page.goto("/djseogu/?nocount=1#home"); await settle(page);
  expect(await page.evaluate(() => Object.keys(localStorage).filter((k) => k.endsWith("edu.appVerNc")).length), "제외 중 첫 열기 표시").toBe(1);
  await page.goto("/djseogu/?nocount=0#home"); await settle(page);
  const s = await sent(page);
  expect(s, "새로").toContain("방문-새로"); expect(s, "다시 아님").not.toContain("방문-다시");
});
test("R2 기존 사용자(예전 버전 기록 있음, 제외 이력 없음)는 예전처럼 '방문-다시'", async ({ page }) => {
  await setup(page.context()); await GCF.collect(page);
  await page.goto("/djseogu/?nocount=1#home"); await settle(page);   // NS 이름 확인용
  const ns = await page.evaluate(() => (Object.keys(localStorage).find((k) => k.endsWith("edu.appVer")) || "").replace(/edu\.appVer$/, ""));
  await page.evaluate((ns) => { localStorage.clear(); localStorage.setItem(ns + "edu.appVer", "0.0.1"); }, ns);
  await page.goto("/djseogu/#home"); await page.reload(); await settle(page);   /* 같은 문서 해시 이동이 아니라 새로 열기 */
  const s = await sent(page);
  expect(s, "다시").toContain("방문-다시"); expect(s, "새로 아님").not.toContain("방문-새로");
});
test("저장이 막힌 브라우저: nocount=1 로 연 이 페이지만 제외", async ({ page }) => {
  await setup(page.context()); await GCF.collect(page);
  await page.addInitScript(() => { const o = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) { if (k === "hyo.nocount") throw new Error("막힘"); return o.call(this, k, v); }; });
  await page.goto("/daedeok/?nocount=1#home"); await settle(page);
  expect((await sent(page)).length, "이 페이지 0").toBe(0);
  await expect(page.locator(".foot").first()).toContainText("방문 통계 제외 중");
  await page.goto("/daedeok/#home"); await page.reload(); await settle(page);
  expect((await sent(page)).length, "다음 방문은 셈(기억 못 함)").toBeGreaterThan(0);
});
test("입구(운영 주소처럼): 이미 열린 입구도 다른 탭 제외 켜기 뒤 '입구-선택' 안 보냄·표시", async ({ context, baseURL }) => {
  await setup(context);
  await context.route(/^https:\/\/hyoforest\.com\//, async (r) => { const u = r.request().url().replace("https://hyoforest.com", baseURL); const res = await r.fetch({ url: u }); await r.fulfill({ response: res }); });
  const a = await context.newPage(); await GCF.collect(a);
  await a.goto("https://hyoforest.com/entry/"); await settle(a);
  const n0 = (await sent(a)).length; expect(n0, "입구 처음엔 보냄").toBeGreaterThan(0);
  await expect(a.locator("#ncNote")).toBeHidden();
  const b = await context.newPage(); await b.goto("https://hyoforest.com/entry/?nocount=1"); await settle(b);
  await a.waitForTimeout(300);
  await expect(a.locator("#ncNote"), "다른 탭에서 켜면 표시").toBeVisible();
  await a.evaluate(() => entryCount({ path: "입구-선택-yuseong", title: "x", event: true })); await a.waitForTimeout(500);
  expect((await sent(a)).length, "켠 뒤 안 보냄").toBe(n0);
});
test("입구 표시: 켜기·끄기·저장 실패", async ({ context, baseURL }) => {
  await setup(context);
  await context.route(/^https:\/\/hyoforest\.com\//, async (r) => { const u = r.request().url().replace("https://hyoforest.com", baseURL); const res = await r.fetch({ url: u }); await r.fulfill({ response: res }); });
  const a = await context.newPage(); await GCF.collect(a);
  await a.goto("https://hyoforest.com/entry/?nocount=1"); await settle(a);
  await expect(a.locator("#ncNote")).toHaveText("이 기기(브라우저)는 방문 통계 제외 중");
  await a.goto("https://hyoforest.com/entry/?nocount=0"); await settle(a);
  await expect(a.locator("#ncNote")).toHaveText("이 기기의 방문 통계 제외를 껐어요");
  const b = await context.newPage(); await GCF.collect(b);
  await b.addInitScript(() => { const o = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) { if (k === "hyo.nocount") throw new Error("막힘"); return o.call(this, k, v); }; });
  await b.goto("https://hyoforest.com/entry/?nocount=1"); await settle(b);
  await expect(b.locator("#ncNote")).toContainText("이 페이지만");
  expect((await sent(b)).length, "저장 실패여도 이 페이지는 안 보냄").toBe(0);
});

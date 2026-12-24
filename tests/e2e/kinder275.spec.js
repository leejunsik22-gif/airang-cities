/* 275(2026-12-24 대표 "빨리 열어도 문제 안 생기는 것부터"): 유치원 공개 — 공개 상태일 때 메뉴·목록·검색·상세가 깨지지 않는지.
   자료는 유치원알리미 누리집과 대조한 공개 정보 5건(5개 구 1곳씩)을 본뜬 시험값. 아이 정보 없음. */
const { test, expect } = require("@playwright/test");
const GCF = require("./_gcfake");
test.use({ serviceWorkers: "block" });   /* 서비스 워커가 보낸 요청은 page.route 를 지나치므로 막음(151 §5) */
const only = (info) => test.skip(info.project.name !== "폰390", "한 번만");
const K = (id, n, type, gu, dong, addr, cap, kids, bus) => ({ id, n, type, gu, dong, addr, tel: "", hp: "", time: "08:00~19:00", head: "", open: "2012-03-01",
  cap, capBy: { 3: Math.round(cap / 3), 4: Math.round(cap / 3), 5: cap - 2 * Math.round(cap / 3), mix: 0, sp: 0 }, kids: { 3: kids, 4: 0, 5: 0, mix: 0, sp: 0 },
  cls: { 3: 1, 4: 1, 5: 1, mix: 0, sp: 0 }, lat: "", lng: "", bus: { yn: bus ? "Y" : "N", cnt: bus }, after: { cls: 1, kids: 5, time: "" }, term: "20262" });
const KIN = { updated_at: "2026-12-24 05:40:00", source: "유치원 알리미 (교육부·한국교육학술정보원) 공시정보", count: 3, kinders: [
  K("k1", "그린유치원", "사립(사인)", "유성구", "송강동", "대전광역시 유성구 구즉로 25", 212, 183, 3),
  K("k2", "구즉초등학교병설유치원", "공립(병설)", "유성구", "봉산동", "대전광역시 유성구 테스트로 1", 42, 9, 0),
  K("k3", "BK꿈사랑유치원", "사립(사인)", "유성구", "전민동", "대전광역시 유성구 테스트로 2", 126, 18, 1),
  { ...K("k4", "값없음유치원", "공립(병설)", "유성구", "봉명동", "대전광역시 유성구 테스트로 3", 0, 0, 0), cap: null, capBy: { 3: null, 4: null, 5: null, mix: null, sp: null }, kids: { 3: null, 4: null, 5: null, mix: null, sp: null }, bus: { yn: "Y", cnt: null } },
  /* v3(피트 재검수): 일부 나이 현원만 빠진 곳 — 합계·공시 여유를 부분 합으로 만들지 않음 */
  { ...K("k5", "일부없음유치원", "사립(사인)", "유성구", "노은동", "대전광역시 유성구 테스트로 4", 60, 20, 0), kids: { 3: 20, 4: null, 5: 0, mix: 0, sp: 0 } }] };
async function setup(page, published) {
  await GCF.collect(page);
  await page.route(/gc\.zgo\.at\/count\.js/, (r) => r.fulfill({ status: 200, contentType: "text/javascript", body: GCF.BODY }));
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  await page.route(/kinder\.json/, (r) => published ? r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(KIN) }) : r.fulfill({ status: 404, body: "" }));
  const ST = JSON.parse(require("fs").readFileSync(require("path").join(__dirname, "..", "..", "data", "yuseong", "_status.json"), "utf8"));
  ST.files["kinder.json"] = { ...(ST.files["kinder.json"] || {}), published };
  await page.route(/_status\.json/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(ST) }));
  await page.addInitScript(() => { try { localStorage.setItem("yuseong:edu.installDone", "1"); } catch (e) {} });
}
test("275 유치원 공개: 홈 메뉴 → 목록 3곳 → 검색 → 상세(현원·통학버스)", async ({ page }, info) => {
  only(info); await setup(page, true); const errs = []; page.on("pageerror", (e) => { if (!/serviceWorker/.test(String(e))) errs.push(String(e)); });   /* 통계 틀(sandbox) 안 serviceWorker 읽기 오류는 시험에서 워커를 막아 생기는 것 */
  await page.goto("/yuseong/#home"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(500);
  await expect(page.locator(`[onclick*="go('kinders')"], a[href="#kinders"]`).first(), "홈에 유치원 메뉴").toBeVisible();
  await page.goto("/yuseong/#kinders"); await page.waitForTimeout(800);
  const txt = await page.locator("#view").innerText();
  expect(txt).toContain("그린유치원"); expect(txt).toContain("구즉초등학교병설유치원"); expect(txt, "빈자리 대신 공시 여유").toMatch(/공시 여유/); expect(txt).not.toMatch(/빈자리/); expect(txt, "입학 가능 인원 아님 안내").toMatch(/실제 입학 가능 인원이 아니에요/);
  expect(txt, "값 없는 곳은 0 이 아니라 정보 없음").toMatch(/값없음유치원[\s\S]{0,40}정원 정보 없음/); expect(txt, "합계에서 빼고 알림(값없음+일부없음)").toMatch(/정보 없음 2곳 제외/);
  await page.fill("#kinq", "그린"); await page.waitForTimeout(700);
  expect(await page.locator("#view .school").count(), "검색 결과 1곳").toBe(1);
  await page.locator("#view .school").first().click(); await page.waitForTimeout(600);
  const d = await page.locator("#view").innerText(); expect(d).toContain("그린유치원"); expect(d).toMatch(/183/); expect(d, "원장 칸 없음").not.toMatch(/원장/); expect(d).toMatch(/실제 입학 가능 인원이 아니에요/);
  await page.goto("/yuseong/#kinder/k4"); await page.waitForTimeout(500); const d4 = await page.locator("#view").innerText();
  expect(d4, "값 없음 상세: 정보 없음").toMatch(/정보 없음/); expect(d4, "null 글자 노출 없음").not.toMatch(/null|undefined|NaN/); expect(d4, "차량 대수 없으면 숫자 없이 운영").toMatch(/통학버스\s*운영(?!\s*\()/);
  await page.goto("/yuseong/#kinder/k5"); await page.waitForTimeout(500); const d5 = await page.locator("#view").innerText();
  expect(d5, "v3 일부 없음: 현원 합계 정보 없음").toMatch(/현원[\s\S]{0,20}정보 없음/); expect(d5, "부분 합 20 을 합계로 쓰지 않음").not.toMatch(/공시 여유[\s\S]{0,10}40/);
  expect(errs, "화면 오류 없음").toEqual([]);
});
test("275 유치원 비공개(지금 운영과 같은 상태): 홈에 유치원 메뉴 숨김", async ({ page }, info) => {
  only(info); await setup(page, false);
  await page.goto("/yuseong/#home"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(500);
  expect(await page.locator(`[onclick*="go('kinders')"]`).count(), "보류 메뉴 숨김").toBe(0);
});

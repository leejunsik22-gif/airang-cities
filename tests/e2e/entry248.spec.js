// 248: 입구 화면 방문 세기 — 운영 주소에서만, 샌드박스 틀 안에서만, 보내는 값은 화면 이름·이벤트·도메인뿐
const { test, expect } = require("@playwright/test");
const FAKE = `window.goatcounter=window.goatcounter||{};window.goatcounter.count=function(d){parent.postMessage({stub:d,ls:(function(){try{return String(window.localStorage)}catch(e){return "err"}})()},"*")};`;

async function openAsProd(page, base, query = "") {
  const html = await (await page.request.get(base + "/entry/")).text();
  await page.route(/gc\.zgo\.at\/count\.js/, (r) => r.fulfill({ contentType: "application/javascript", body: FAKE }));
  await page.route(/goatcounter\.com|raw\.githubusercontent\.com|fonts\.(googleapis|gstatic)\.com/, (r) => r.abort());
  await page.route(/^https:\/\/hyoforest\.com\/(\?.*)?$/, (r) => r.fulfill({ contentType: "text/html; charset=utf-8", body: html }));
  await page.route(/^https:\/\/hyoforest\.com\/(img|icon)/, (r) => r.fulfill({ status: 404, body: "" }));
  await page.addInitScript(() => { window.__c = []; addEventListener("message", (e) => { if (e.data && e.data.stub) window.__c.push(e.data); }); });
  await page.goto("https://hyoforest.com/" + query);
}

test("248 운영 주소: 입구 보기·하루 1명 신호가 샌드박스 틀로만 나감", async ({ page, baseURL }) => {
  await openAsProd(page, baseURL);
  await expect.poll(() => page.evaluate(() => window.__c.length), { timeout: 8000 }).toBeGreaterThanOrEqual(3);
  const c = await page.evaluate(() => window.__c);
  const paths = c.map((x) => x.stub.path);
  expect(paths).toContain("/입구");
  expect(paths).toContain("입구-하루");
  expect(paths).toContain("입구-새로");
  for (const x of c) {
    expect(Object.keys(x.stub).every((k) => ["path", "title", "event", "referrer"].includes(k))).toBe(true);
    expect(x.ls).toBe("null");   // 틀 안에서는 저장 칸을 못 봄
  }
  expect(await page.locator('iframe[title="방문 통계"]').getAttribute("sandbox")).toBe("allow-scripts");
  // 같은 날 다시 열면 '입구-하루'는 다시 안 보냄
  await page.reload();
  await page.waitForTimeout(2500);
  const again = await page.evaluate(() => window.__c.map((x) => x.stub.path));
  expect(again).not.toContain("입구-하루");
});

test("248 시험 주소·nocount·관리자 기기는 세지 않음", async ({ page, baseURL }) => {
  await page.route(/goatcounter\.com|gc\.zgo\.at|raw\.githubusercontent\.com/, (r) => r.abort());
  await page.goto("/entry/");
  await page.waitForTimeout(800);
  expect(await page.locator('iframe[title="방문 통계"]').count()).toBe(0);
  await page.unrouteAll();
  await openAsProd(page, baseURL, "?nocount=1");
  await page.waitForTimeout(2000);
  expect(await page.evaluate(() => window.__c.length)).toBe(0);
  await page.evaluate(() => localStorage.setItem("djseogu:edu.admin", "1"));
  await page.goto("https://hyoforest.com/");
  await page.waitForTimeout(2000);
  expect(await page.evaluate(() => window.__c.length)).toBe(0);
});

test("248 피트 보완: 아이 정보가 저장돼 있어도 보내는 값에 섞이지 않고, 정해진 이름만 나감", async ({ page, baseURL }) => {
  await page.addInitScript(() => {   // 가상 아이 정보(구 화면이 같은 주소 저장 칸에 두는 형태 흉내)
    try { localStorage.setItem("djseogu:edu.kids", JSON.stringify([{ ic: "곰", school: "가상초등학교", aca: "가상수학", allergy: [1, 5] }])); localStorage.setItem("djseogu:edu.kidlock", "가상잠금"); } catch (e) {}
  });
  await openAsProd(page, baseURL);
  await expect.poll(() => page.evaluate(() => window.__c.length), { timeout: 8000 }).toBeGreaterThanOrEqual(3);
  await page.evaluate(() => { pick("djseogu"); pick("../../x?y=1"); });
  await page.waitForTimeout(1500);
  const c = await page.evaluate(() => window.__c.map((x) => x.stub));
  const all = JSON.stringify(c);
  for (const w of ["가상초등학교", "가상수학", "가상잠금", "kids", "allergy", "?", "x?y"]) expect(all).not.toContain(w);
  const allowed = new Set(["/입구", "입구-하루", "입구-새로", "입구-다시", "입구-선택-djseogu"]);
  for (const x of c) expect(allowed.has(x.path)).toBe(true);
  expect(c.map((x) => x.path)).toContain("입구-선택-djseogu");
});

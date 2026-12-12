/* 205: 급식·병원 동시 오픈(대표 승인 12-12, HYO-022) — 알레르기 번호만 휴대폰 저장 · 백업·불러오기 · 식단/병원/응급실 안내 문구
   - 알레르기 값·겹침 여부가 어떤 요청(같은 서버 포함)에도 실리지 않는지(가상 값)
   - 백업 코드로 지운 뒤 되살리기
   - 병원: 방문 전 전화 확인 안내, 응급실 119 우선·직통 전화 단추 없음, 전화번호 불일치 1곳 제외(자료가 있을 때)
   시험 자료: 급식·병원이 공개된 시험 data/ 가 있을 때만 화면 확인(없으면 건너뜀). */
const { test, expect } = require("@playwright/test");
const fs = require("fs"), path = require("path");
const DATA = (g, f) => path.join(__dirname, "..", "..", "data", g, f);
const hasMeals = (g) => fs.existsSync(DATA(g, "meals.json"));
const hasHosp = (g) => fs.existsSync(DATA(g, "hospitals.json"));

async function noOutside(page) { await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort()); }

test("205 알레르기 번호 저장·⚠ 표시·안전 보증 아님 안내·요청 0건", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  test.skip(!hasMeals("yuseong"), "시험 data 에 급식 없음");
  test.setTimeout(120000);
  const reqs = [];
  page.on("request", (q) => reqs.push({ url: decodeURIComponent(q.url()), body: q.postData() || "" }));
  await noOutside(page);
  const M = JSON.parse(fs.readFileSync(DATA("yuseong", "meals.json"), "utf8"));
  const code = Object.keys(M.schools).find((k) => (M.schools[k] || []).some((m) => m[2].some((d) => /(^|\.)2(\.|$)/.test(d[1]))));
  expect(code, "우유(2)가 든 식단 학교").toBeTruthy();
  await page.goto(`/yuseong/#school/${code}`); await page.waitForLoadState("networkidle");
  await page.evaluate(() => localStorage.setItem(NS + "edu.installDone", "1"));
  await page.reload(); await page.waitForTimeout(800);
  await expect(page.locator(".al-warn").first()).toContainText("안전하다는 뜻은 아니에요");
  await expect(page.locator("body")).toContainText("학교 공지를 확인하세요");
  await page.locator("text=우리 아이 알레르기 고르기").first().click();
  await expect(page.locator(".al-note")).toContainText("이 휴대폰에만 저장");
  await page.locator("text=확인했어요, 고를게요").click();
  await page.locator('button[onclick="alToggle(2)"]').click();
  await page.locator('button[onclick="alToggle(5)"]').click();
  await page.locator("#sheet >> text=완료").click(); await page.waitForTimeout(500);
  expect(await page.evaluate(() => myAl())).toEqual([2, 5]);
  await expect(page.locator("body")).toContainText("등록한 항목(우유·대두)이 학교 식단표에 표시돼 있어요");
  expect(await page.locator("text=⚠ 우유").count() + await page.locator("span:has-text('⚠️')").count()).toBeGreaterThan(0);
  /* 다시 열어도 남아 있음 */
  await page.reload(); await page.waitForTimeout(800);
  expect(await page.evaluate(() => myAl())).toEqual([2, 5]);
  /* 마이 화면 카드 */
  await page.goto(`/yuseong/#my`); await page.waitForTimeout(600);
  await expect(page.locator("body")).toContainText("우리 아이 알레르기");
  await expect(page.locator("body")).toContainText("내 정보 백업");
  /* 요청 검사: 알레르기 이름·저장 키·번호 목록이 어떤 요청에도 없음 */
  const bad = reqs.filter((r) => /edu\.al|우유|대두|\[2,5\]|al=|allerg/i.test(r.url + " " + r.body));
  expect(bad, JSON.stringify(bad.slice(0, 3))).toEqual([]);
  expect(reqs.filter((r) => r.body).length, "POST 본문 있는 요청 0").toBe(0);
  info.attach("requests", { body: JSON.stringify(reqs.map((r) => r.url), null, 1), contentType: "application/json" });
});

test("205 백업 코드 → 지우기 → 불러오기로 되살림 · 이상한 코드 거부", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  await noOutside(page);
  await page.goto(`/yuseong/#my`); await page.waitForLoadState("networkidle");
  await page.evaluate(() => { store("edu.al", "[1,7]"); store("edu.alOk", "1"); store("edu.favs", JSON.stringify([{ t: "hosp", id: "가상|주소", n: "가상의원", sub: "", route: "hosp" }])); });
  const code = await page.evaluate(() => bkMake());
  expect(code.startsWith("HYOSUP1-")).toBeTruthy();
  await page.evaluate(() => { ["edu.al", "edu.alOk", "edu.favs"].forEach((k) => localStorage.removeItem(NS + k)); });
  expect(await page.evaluate(() => myAl())).toEqual([]);
  await page.locator("text=내 정보 백업 · 불러오기").first().click();
  await page.fill("#bkIn", "메모: " + code + " 끝");
  await page.locator("#sheet button:text-is(\"불러오기\")").click(); await page.waitForTimeout(500);
  expect(await page.evaluate(() => myAl())).toEqual([1, 7]);
  expect(await page.evaluate(() => JSON.parse(store("edu.favs"))[0].n)).toBe("가상의원");
  /* 허용 밖 키·이상한 값은 받지 않음 */
  const evil = await page.evaluate(() => { const o = { v: 1, app: "hyoforest", d: { "edu.kids": "[{\"name\":\"x\"}]", "edu.al": "[99]", "edu.region": "<img>" } }; let b = ""; new TextEncoder().encode(JSON.stringify(o)).forEach((c) => { b += String.fromCharCode(c); }); return "HYOSUP1-" + btoa(b).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); });
  expect(await page.evaluate((c) => bkApply(c), evil)).toBe(0);
  expect(await page.evaluate(() => store("edu.kids"))).toBeNull();
  expect(await page.evaluate(() => bkApply("아무 글"))).toBe(0);
});

test("205 병원: 방문 전 전화 안내 · 응급실 119 우선·직통 전화 없음 · 불일치 1곳 제외", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  test.skip(!hasHosp("yuseong"), "시험 data 에 병원 없음");
  await noOutside(page);
  await page.goto(`/yuseong/#hosp`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(800);
  await expect(page.locator(".hs-call-first")).toContainText("방문 전 꼭 전화로 확인하세요");
  await expect(page.locator("body")).not.toContainText("도안누리소아청소년과의원");
  await page.locator("button:has-text('응급실')").first().click(); await page.waitForTimeout(500);
  await expect(page.locator(".er-first")).toContainText("응급상황은 먼저 119에 전화하세요");
  await expect(page.locator(".er-first")).toContainText("위치 참고용");
  const telInRows = await page.locator(".lift a[href^='tel:']:not([href='tel:119'])").count();
  expect(telInRows, "응급실 목록 직통 전화 단추 0").toBe(0);
  await expect(page.locator("body")).not.toContainText("24시간 진료");
  const HJ = JSON.parse(fs.readFileSync(DATA("yuseong", "hospitals.json"), "utf8"));
  if ((HJ.er || []).length) { await page.evaluate((x) => hsSheet(x), HJ.er[0]); await page.waitForTimeout(300); expect(await page.locator("#sheet a[href^='tel:']:not([href='tel:119'])").count(), "응급실 상세 직통 전화 0").toBe(0); }
});

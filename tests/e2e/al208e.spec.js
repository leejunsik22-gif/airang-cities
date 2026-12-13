/* 208e(2026-12-13 대표 결정 df0a48·d2a2f0·ac3605·d3cbb8) — 가상 자료만 사용
   1) 알레르기 기능 완전 꺼짐(AL_OFF): 기기에 가상 알레르기 값이 있어도 읽지도 보여 주지도 않음, 어떤 요청에도 실리지 않음, 값은 건드리지 않음
   2) 백업: 알레르기 번호·학교급·학교/학원/병원 장소를 담지도 받지도 않음(옛 형식 코드 포함)
   3) 처리방침: 운영 '곁나루' · 보호 담당 '곁나루 개인정보 담당' · hyoforest.kr@gmail.com, '개인 〔…〕' 문구·다른 사업 정보 없음
   4) 알레르기 지우기 실패 때 '지웠어요' 알림 금지 · 숙소 광고(펜션·객실 예약) 화면에 없음 */
const { test, expect } = require("@playwright/test");
const fs = require("fs"), path = require("path");
const DATA = (g, f) => path.join(__dirname, "..", "..", "data", g, f);
async function noOutside(page) { await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort()); }
const only = (info) => test.skip(info.project.name !== "폰390", "한 번만");

test("208e 알레르기 꺼짐 — 기기에 가상 값이 있어도 읽지·보여 주지 않음, 요청 0건, 값은 그대로", async ({ page }, info) => {
  only(info); test.setTimeout(120000);
  const reqs = []; page.on("request", (q) => reqs.push(decodeURIComponent(q.url()) + " " + (q.postData() || "")));
  await noOutside(page);
  await page.goto("/yuseong/#my"); await page.waitForLoadState("networkidle");
  await page.evaluate(() => { localStorage.setItem(NS + "edu.installDone", "1"); store("edu.al", "[2,5]"); store("edu.alOk", "1"); });
  expect(await page.evaluate(() => AL_OFF)).toBe(true);
  for (const h of ["#my", "#home", "#privacy"]) {
    await page.goto("/yuseong/" + h); await page.waitForTimeout(700);
    expect(await page.evaluate(() => myAl())).toEqual([]);
    await expect(page.locator("body")).not.toContainText("우리 아이 알레르기");
    await expect(page.locator("body")).not.toContainText("⚠ 표시: 등록한 항목");
    expect(await page.locator("span:has-text('⚠️')").count()).toBe(0);
  }
  /* 급식 화면(시험 data 에 급식이 있으면) — 공통 안내는 남고 개인 표시·고르기 링크는 없음 */
  if (fs.existsSync(DATA("yuseong", "meals.json"))) {
    const M = JSON.parse(fs.readFileSync(DATA("yuseong", "meals.json"), "utf8")); const code = Object.keys(M.schools)[0];
    await page.goto(`/yuseong/#school/${code}`); await page.waitForTimeout(800);
    await expect(page.locator("body")).not.toContainText("우리 아이 알레르기 고르기");
    expect(await page.locator("span:has-text('⚠️')").count()).toBe(0);
  }
  await page.evaluate(() => alSheet()); expect(await page.locator("#sheet").count(), "알레르기 고르기 창 안 열림").toBe(0);
  await page.evaluate(() => alToggle(3)); expect(await page.evaluate(() => store("edu.al"))).toBe("[2,5]");   /* 쓰기도 안 함·기존 값 보존 */
  const bad = reqs.filter((r) => /edu\.al|우유|대두|\[2,5\]|allerg/i.test(r));
  expect(bad, bad.slice(0, 3).join("\n")).toEqual([]);
});

test("208e 백업 — 알레르기·학교급·학교/학원/병원 장소 제외, 옛 형식 코드도 걸러 받음", async ({ page }, info) => {
  only(info);
  await noOutside(page);
  await page.goto("/yuseong/#my"); await page.waitForLoadState("networkidle");
  const F = [{ k: "hosp:가상|주소", t: "hosp", id: "가상|주소", n: "가상의원" }, { k: "school:S1", t: "school", id: "S1", n: "가상초" }, { k: "aca:A1", t: "aca", id: "A1", n: "가상학원" }, { k: "bene:B1", t: "bene", id: "B1", n: "가상혜택" }];
  await page.evaluate((F) => { store("edu.al", "[1,7]"); store("edu.alOk", "1"); store("edu.level", "elem"); store("edu.region", "yuseong"); store("edu.favs", JSON.stringify(F)); }, F);
  const d = await page.evaluate(() => { const c = bkMake(); const b = c.slice(8).replace(/-/g, "+").replace(/_/g, "/"); const bin = atob(b + "===".slice((b.length + 3) % 4)); return JSON.parse(new TextDecoder().decode(Uint8Array.from(bin, (x) => x.charCodeAt(0)))).d; });
  expect(Object.keys(d).sort()).toEqual(["edu.favs", "edu.region"]);
  expect(JSON.parse(d["edu.favs"]).map((f) => f.t)).toEqual(["bene"]);
  /* 옛 형식 코드(알레르기·학교급·병원/학교 장소 포함)를 새 기기에 불러옴 */
  const old = await page.evaluate((F) => { const o = { v: 1, app: "hyoforest", d: { "edu.al": "[1,7]", "edu.alOk": "1", "edu.level": "high", "edu.region": "yuseong", "edu.favs": JSON.stringify(F) } }; let b = ""; new TextEncoder().encode(JSON.stringify(o)).forEach((c) => { b += String.fromCharCode(c); }); return "HYOSUP1-" + btoa(b).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); }, F);
  await page.evaluate(() => Object.keys(localStorage).filter((k) => k.startsWith(NS)).forEach((k) => localStorage.removeItem(k)));
  await page.evaluate((c) => bkLoad(c), old); await page.waitForTimeout(300);
  expect(await page.evaluate(() => store("edu.al"))).toBeNull();
  expect(await page.evaluate(() => store("edu.alOk"))).toBeNull();
  expect(await page.evaluate(() => store("edu.level"))).toBeNull();
  expect(await page.evaluate(() => favs().map((f) => f.t))).toEqual(["bene"]);
  /* 허용 밖·이상한 값 거부(205 시험 이어받음) */
  const evil = await page.evaluate(() => { const o = { v: 1, app: "hyoforest", d: { "edu.kids": "[{\"name\":\"x\"}]", "edu.al": "[1]", "edu.region": "<img>" } }; let b = ""; new TextEncoder().encode(JSON.stringify(o)).forEach((c) => { b += String.fromCharCode(c); }); return "HYOSUP1-" + btoa(b).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); });
  expect(await page.evaluate((c) => bkApply(c), evil)).toBe(0);
  expect(await page.evaluate(() => store("edu.kids"))).toBeNull();
  /* 안내 문구 */
  await page.goto("/yuseong/#my"); await page.waitForTimeout(500);
  await page.locator("text=내 정보 백업 · 불러오기").first().click();
  await expect(page.locator("#sheet")).toContainText("관심 지역과 저장한 행사·도서관·혜택");
  await expect(page.locator("#sheet")).not.toContainText("알레르기");
});

test("208e 처리방침 — 곁나루·담당·전용 메일, 개인 성명 칸 문구·다른 사업 정보 없음, 알레르기 문장 없음", async ({ page }, info) => {
  only(info);
  await noOutside(page);
  await page.goto("/yuseong/#privacy"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(500);
  const t = await page.locator("#view").innerText();
  for (const w of ["곁나루", "곁나루 개인정보 담당", "hyoforest.kr@gmail.com", "사업자등록 준비 중인 운영 브랜드"]) expect(t, w).toContain(w);
  for (const w of ["개인 〔", "운영자 성명", "전자우편 또는 전화", "곁나루 상호", "라그릴스", "펜션", "용인", "우리 아이 알레르기", "알레르기 번호는 보호자가"]) expect(t, w).not.toContain(w);
});

test("208e 알레르기 지우기 — 실패하면 '지웠어요' 대신 실패 안내", async ({ page }, info) => {
  only(info);
  await noOutside(page);
  await page.goto("/yuseong/#my"); await page.waitForLoadState("networkidle");
  await page.evaluate(() => { store("edu.al", "[1]"); Storage.prototype.removeItem = function () { throw new Error("가상 실패"); }; alClear(); });
  await expect(page.locator("#toast")).toContainText("지우지 못했어요");
  await page.reload(); await page.waitForLoadState("networkidle");
  await page.evaluate(() => { store("edu.al", "[1]"); Storage.prototype.removeItem = function () {}; alClear(); });   /* 지운 척만 하고 남는 경우 */
  await expect(page.locator("#toast")).toContainText("지우지 못했어요");
  await page.reload(); await page.waitForLoadState("networkidle");
  await page.evaluate(() => { store("edu.al", "[1]"); alClear(); });
  await expect(page.locator("#toast")).toContainText("이 휴대폰에서 지웠어요");
});

test("208e 숙소 광고(펜션·객실 예약) — 효숲 화면에 나오지 않음", async ({ page }, info) => {
  only(info);
  await noOutside(page);
  expect(await page.goto("/yuseong/").then(() => page.evaluate(() => AD))).toBeNull();
  for (const h of ["#home", "#ad", "#my", "#about", "#saved", "#hosp"]) {
    await page.goto("/yuseong/" + h); await page.waitForTimeout(500);
    const t = await page.locator("body").innerText();
    for (const w of ["펜션", "객실 예약", "라그릴스"]) expect(t, `${h} ${w}`).not.toContain(w);
  }
  await page.goto("/yuseong/#ad"); await page.waitForTimeout(500);
  expect(page.url()).not.toMatch(/#ad$/);
});

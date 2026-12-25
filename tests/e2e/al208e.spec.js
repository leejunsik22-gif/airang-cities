/* 208e(2026-12-13 대표 결정 df0a48·d2a2f0·ac3605·d3cbb8) — 가상 자료만 사용
   1) 알레르기 기능 완전 꺼짐(AL_OFF): 기기에 가상 알레르기 값이 있어도 읽지도 보여 주지도 않음, 어떤 요청에도 실리지 않음, 값은 건드리지 않음
   2) 백업: 알레르기 번호·학교급·학교/학원/병원 장소를 담지도 받지도 않음(옛 형식 코드 포함)
   3) 처리방침: 운영 '곁나루' · 보호 담당 '곁나루 개인정보 담당' · hyoforest.kr@gmail.com, '개인 〔…〕' 문구·다른 사업 정보 없음
   4) 알레르기 지우기 실패 때 '지웠어요' 알림 금지 · 숙소 광고(펜션·객실 예약) 화면에 없음 */
const ST287 = JSON.parse(require("fs").readFileSync(require("path").join(__dirname, "..", "..", "data", "yuseong", "_status.json"), "utf8")).files;   /* 287 v2: 검문은 허용 목록 — 실제 공개 상태를 바탕에 깔고 시험할 자료만 바꿈 */
const { test, expect } = require("@playwright/test");
const fs = require("fs"), path = require("path");
const DATA = (g, f) => path.join(__dirname, "..", "..", "data", g, f);
async function noOutside(page) { await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort()); }
const only = (info) => test.skip(info.project.name !== "폰390", "한 번만");

test("208e→208i 기기 단위 알레르기(edu.al) 꺼짐 — 기기에 가상 값이 있어도 읽지·보여 주지 않음, 요청 0건, 값은 그대로", async ({ page }, info) => {
  only(info); test.setTimeout(120000);
  const reqs = []; page.on("request", (q) => reqs.push(decodeURIComponent(q.url()) + " " + (q.postData() || "")));
  await noOutside(page);
  await page.goto("/yuseong/#my"); await page.waitForLoadState("networkidle");
  await page.evaluate(() => { localStorage.setItem(NS + "edu.installDone", "1"); store("edu.al", "[2,5]"); store("edu.alOk", "1"); });
  /* 208i(대표 결정 4f4cc8): 아이별 알레르기는 켬(AL_OFF=false). 205의 '기기 하나에 하나' 알레르기(edu.al)는 계속 꺼 둠(AL_DEVICE_OFF) */
  expect(await page.evaluate(() => AL_DEVICE_OFF)).toBe(true);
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
  await page.evaluate((F) => { store("edu.al", "[1,7]"); store("edu.alOk", "1"); store("edu.level", "elem"); store("edu.region", JSON.stringify({ gu: "유성구", dong: "봉명동" })); store("edu.favs", JSON.stringify(F)); }, F);
  const d = await page.evaluate(() => { const c = bkMake(); const b = c.slice(8).replace(/-/g, "+").replace(/_/g, "/"); const bin = atob(b + "===".slice((b.length + 3) % 4)); return JSON.parse(new TextDecoder().decode(Uint8Array.from(bin, (x) => x.charCodeAt(0)))).d; });
  expect(Object.keys(d).sort()).toEqual(["edu.favs", "edu.region"]);
  expect(JSON.parse(d["edu.favs"]).map((f) => f.t)).toEqual(["bene"]);
  /* 옛 형식 코드(알레르기·학교급·병원/학교 장소 포함)를 새 기기에 불러옴 */
  const old = await page.evaluate((F) => { const o = { v: 1, app: "hyoforest", d: { "edu.al": "[1,7]", "edu.alOk": "1", "edu.level": "high", "edu.region": JSON.stringify({ gu: "유성구", dong: "" }), "edu.favs": JSON.stringify(F) } }; let b = ""; new TextEncoder().encode(JSON.stringify(o)).forEach((c) => { b += String.fromCharCode(c); }); return "HYOSUP1-" + btoa(b).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); }, F);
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

test("208e→208i-p 처리방침 — 개인 운영 성명 확인 칸·전용 메일, 다른 사업 정보 없음, 알레르기 문장 없음", async ({ page }, info) => {
  only(info);
  await noOutside(page);
  await page.goto("/yuseong/#privacy"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(500);
  const t = await page.locator("#view").innerText();
  /* 208i-p(91cfd7): 개인 운영·대표 성명 확인 칸·보호책임자 본인 */
  /* 219: 운영 반영 — 대표 성명 확정 */
  for (const w of ["곁나루", "개인 이준식", "hyoforest.kr@gmail.com"]) expect(t, w).toContain(w);
  for (const w of ["곁나루 개인정보 담당", "사업자등록 준비 중인 운영 브랜드", "전자우편 또는 전화", "곁나루 상호", "〔운영자 성명 — 대표 확인〕", "라그릴스", "펜션", "용인", "우리 아이 알레르기", "알레르기 번호는 보호자가"]) expect(t, w).not.toContain(w);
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

/* ───── 208f: 피트 HYO-030 보완 ───── */
test("208f 옛 키 옮기기 — 알레르기 꺼진 동안 옛 edu.al·edu.alOk 는 읽지·복사하지 않음(다른 옛 값은 옮김)", async ({ page }, info) => {
  only(info);
  await noOutside(page);
  await page.addInitScript(() => { if (!sessionStorage.getItem("s208f")) { sessionStorage.setItem("s208f", "1"); localStorage.clear(); localStorage.setItem("edu.al", "[2,5]"); localStorage.setItem("edu.alOk", "1"); localStorage.setItem("edu.installDone", "1"); } });
  await page.goto("/yuseong/"); await page.waitForLoadState("networkidle");
  const r = await page.evaluate(() => ({ al: localStorage.getItem(NS + "edu.al"), ok: localStorage.getItem(NS + "edu.alOk"), other: localStorage.getItem(NS + "edu.installDone"), orig: localStorage.getItem("edu.al"), mig: !!localStorage.getItem("airang.nsMigrated") }));
  expect(r.mig, "옮기기 실행됨").toBe(true);
  expect(r.other, "다른 옛 값은 옮김").toBe("1");
  expect(r.al, "알레르기 복사 안 함").toBeNull();
  expect(r.ok).toBeNull();
  expect(r.orig, "원본은 그대로(지우지 않음)").toBe("[2,5]");
});

test("208f 백업 — 담는 칸 제한, 불러오기는 기존 저장을 밀어내지 않음", async ({ page }, info) => {
  only(info);
  await noOutside(page);
  await page.goto("/yuseong/#my"); await page.waitForLoadState("networkidle");
  const dec = (c) => { const b = c.slice(8).replace(/-/g, "+").replace(/_/g, "/"); const bin = atob(b + "===".slice((b.length + 3) % 4)); return JSON.parse(new TextDecoder().decode(Uint8Array.from(bin, (x) => x.charCodeAt(0)))).d; };
  const d = await page.evaluate((src) => { store("edu.favs", JSON.stringify([{ k: "bene:B1", t: "bene", id: "B1", n: "가상혜택", sub: "가상 메모", route: "bene/B1", at: "2026-12-13", secret: "가상비밀", kid: "가상아이" }])); const c = bkMake(); return eval(src)(c); }, dec.toString());
  const f = JSON.parse(d["edu.favs"])[0];
  expect(Object.keys(f).sort()).toEqual(["at", "id", "k", "n", "route", "t"]);
  /* 저장함이 가득 찬(100개) 기기에 불러와도 기존 학교·병원은 그대로 */
  const full = Array.from({ length: 100 }, (_, i) => ({ k: "hosp:H" + i, t: "hosp", id: "H" + i, n: "가상의원" + i, sub: "", route: "hosp", at: "" }));
  const code = await page.evaluate(() => bkMake());
  const after = await page.evaluate(([full, code]) => { store("edu.favs", JSON.stringify(full)); bkApply(code); return favs(); }, [full, code]);
  expect(after.length).toBe(100); expect(after.every((x) => x.t === "hosp")).toBe(true);
  /* 자리가 1개 남으면 그 자리만 채움 */
  const after2 = await page.evaluate(([full, code]) => { store("edu.favs", JSON.stringify(full.slice(0, 99))); bkApply(code); return favs(); }, [full, code]);
  expect(after2.length).toBe(100); expect(after2.slice(0, 99).every((x) => x.t === "hosp")).toBe(true); expect(after2[99].t).toBe("bene");
});

test("208f 옛 아이 정보 지우기 — 실패하면 '지웠어요' 대신 실패 안내", async ({ page }, info) => {
  only(info);
  await noOutside(page);
  await page.goto("/yuseong/#my"); await page.waitForLoadState("networkidle");
  await page.evaluate(() => { localStorage.setItem(NS + "edu.kids", "[{\"name\":\"가상\"}]"); Storage.prototype.removeItem = function () {}; kidOldDelete(); kidOldDelete(); });
  await expect(page.locator("#toast")).toContainText("지우지 못했어요");
  await page.reload(); await page.waitForLoadState("networkidle");
  await page.evaluate(() => { localStorage.setItem(NS + "edu.kids", "[{\"name\":\"가상\"}]"); kidOldDelete(); kidOldDelete(); });
  await expect(page.locator("#toast")).toContainText("지웠어요");
  expect(await page.evaluate(() => localStorage.getItem(NS + "edu.kids"))).toBeNull();
});

test("208f 급식(가상 식단 자료) — 알레르기 꺼짐: 식단표 공통 번호는 보이고, 개인 ⚠·고르기 링크는 없음", async ({ page }, info) => {
  only(info);
  await noOutside(page);
  const CODE = "7451058";
  const t = new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10).replace(/-/g, "");
  const MEALS = { updated_at: "2026-12-14", from: t, to: t, schools: { [CODE]: [[t, "중식", [["가상우유", "2"], ["가상밥", ""], ["가상땅콩조림", "4.5"]], "600"]] } };
  await page.route(/meals\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(MEALS) }));
  await page.route(/_status\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ files: { ...ST287, "meals.json": { published: true }, "hospitals.json": { published: false }, "benefits.json": { published: false } } }) }));
  await page.goto("/yuseong/#my"); await page.waitForLoadState("networkidle");
  await page.evaluate(() => { localStorage.setItem(NS + "edu.installDone", "1"); store("edu.al", "[2,5]"); store("edu.alOk", "1"); });
  await page.goto(`/yuseong/#school/${CODE}`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(800);
  const meal = await page.evaluate(() => { const fmt = (d) => d; return { sec: !!document.querySelector("#view") && document.querySelector("#view").innerText.includes("가상우유") }; });
  expect(meal.sec, "가상 식단이 화면에 나옴(시험이 건너뛰어지지 않음)").toBe(true);
  await expect(page.locator("#view")).toContainText("작은 숫자는 학교 식단표에 적힌 알레르기 번호예요");
  await expect(page.locator("#view .al-warn").first()).toContainText("안전하다는 뜻은 아니에요");
  await expect(page.locator("#view")).not.toContainText("우리 아이 알레르기");
  await expect(page.locator("#view")).not.toContainText("등록한 항목");
  expect(await page.locator("#view span:has-text('⚠️')").count(), "개인 ⚠ 표시 0").toBe(0);
  expect(await page.locator("#view sup", { hasText: "2" }).count(), "식단표 공통 번호는 보임").toBeGreaterThan(0);
});

/* ───── 208g: 피트 HYO-031 보완 ───── */
test("208g 백업 — 범위 밖 값(관심 지역·저장 이름·경로)이 섞인 옛 백업은 그 값만 버림, 내보내기도 같은 검사", async ({ page }, info) => {
  only(info);
  await noOutside(page);
  await page.goto("/yuseong/#my"); await page.waitForLoadState("networkidle");
  const mk = (d) => page.evaluate((d) => { const o = { v: 1, app: "hyoforest", d }; let b = ""; new TextEncoder().encode(JSON.stringify(o)).forEach((c) => { b += String.fromCharCode(c); }); return "HYOSUP1-" + btoa(b).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); }, d);
  const good = { k: "bene:B1", t: "bene", id: "B1", n: "가상혜택", route: "bene", at: "2026-12-13" };
  const bads = [
    { k: "bene:B2", t: "bene", id: "B2", n: "가상<img src=x>", route: "bene" },
    { k: "bene:B3", t: "bene", id: "B3", n: "가상혜택3", route: "school/7451058" },
    { k: "bene:B4", t: "bene", id: "B4", n: "가상혜택4", route: "javascript:alert(1)" },
    { k: "bene:B5", t: "bene", id: "B5", n: "x".repeat(81), route: "bene" },
    { k: "bene:WRONG", t: "bene", id: "B6", n: "가상혜택6", route: "bene" },
    { k: "bene:B7", t: "bene", id: "B7", n: "가상혜택7", route: "bene", at: "어제" }];
  for (const [region, want] of [[JSON.stringify({ gu: "유성구", dong: "봉명동" }), { gu: "유성구", dong: "봉명동" }], [JSON.stringify({ gu: "<b>", dong: "" }), null], [JSON.stringify({ gu: "유성구", dong: "봉명동", extra: "가상" }), null], ["\"문자열\"", null], [JSON.stringify({ gu: "유성구", dong: "가상동<>" }), null]]) {
    await page.evaluate(() => Object.keys(localStorage).filter((k) => k.startsWith(NS)).forEach((k) => localStorage.removeItem(k)));
    const code = await mk({ "edu.region": region, "edu.favs": JSON.stringify([good, ...bads]) });
    await page.evaluate((c) => bkApply(c), code);
    expect(await page.evaluate(() => { const v = store("edu.region"); return v ? JSON.parse(v) : null; }), region).toEqual(want);
    expect(await page.evaluate(() => favs().map((f) => f.id))).toEqual(["B1"]);
  }
  /* 내보내기: 기기에 이상한 관심 지역·저장이 있어도 백업 코드에는 안 담김 */
  const d = await page.evaluate((bads) => { store("edu.region", JSON.stringify({ gu: "<b>", dong: "" })); store("edu.favs", JSON.stringify(bads)); const c = bkMake(); const b = c.slice(8).replace(/-/g, "+").replace(/_/g, "/"); const bin = atob(b + "===".slice((b.length + 3) % 4)); return JSON.parse(new TextDecoder().decode(Uint8Array.from(bin, (x) => x.charCodeAt(0)))).d; }, bads);
  expect(d).toEqual({});
  /* 숫자 id 저장도 정상 처리 */
  const n = await page.evaluate(() => { store("edu.favs", JSON.stringify([{ k: "bene:12", t: "bene", id: 12, n: "가상혜택12", route: "bene" }])); return bkFavs(store("edu.favs")); });
  expect(n).toEqual([{ k: "bene:12", t: "bene", id: "12", n: "가상혜택12", route: "bene", at: "" }]);
});

test("208g 옛 아이 정보 지우기 — 저장 목록 조회 오류도 실패로 안내", async ({ page }, info) => {
  only(info);
  await noOutside(page);
  await page.goto("/yuseong/#my"); await page.waitForLoadState("networkidle");
  await page.evaluate(() => { localStorage.setItem(NS + "edu.kids", "[{\"name\":\"가상\"}]"); kidDelAsk = true; const real = Object.keys; Object.keys = function (o) { if (o === localStorage) throw new Error("가상 조회 오류"); return real.apply(this, arguments); }; try { kidOldDelete(); } finally { Object.keys = real; } });
  await expect(page.locator("#toast")).toContainText("지우지 못했어요");
});

/* 208i(2026-12-14 대표 결정 4f4cc8 · 지침 개정 · 우편함 44a8ae) — 아이 추가(그림+색, 글자 입력 없음)·아이별 알레르기·잠금 번호 암호화
   가상 자료만 사용. 시험 학교·학원은 시험 data/ 의 공개 목록에서 고름. 통계(GoatCounter)는 가짜로 받아 보낸 이름만 기록. */
const { test, expect } = require("@playwright/test");
const fs = require("fs"), path = require("path");
const DATA = (g, f) => path.join(__dirname, "..", "..", "data", g, f);
const only = (info) => test.skip(info.project.name !== "폰390", "한 번만");
const GCF = require("./_gcfake");
const FAKE_GC = GCF.BODY;
const L = JSON.parse(fs.readFileSync(DATA("yuseong", "latest.json"), "utf8"));
const SCHOOL = L.schools.find((s) => s.code.trim() && s.level === "초등학교") || L.schools.find((s) => s.code.trim());
const ACA = (() => { try { return JSON.parse(fs.readFileSync(DATA("yuseong", "academies.json"), "utf8")).academies[0]; } catch (e) { return null; } })();

async function setup(page, rec) {
  await GCF.collect(page);
  await page.route(/gc\.zgo\.at\/count\.js/, (r) => r.fulfill({ status: 200, contentType: "text/javascript", body: FAKE_GC }));
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  if (rec) {
    page.on("request", (q) => rec.req.push(decodeURIComponent(q.url()) + " " + JSON.stringify(q.headers()) + " " + (q.postData() || "")));
    page.on("console", (m) => rec.log.push(m.type() + " " + m.text()));
    page.on("pageerror", (e) => rec.log.push("pageerror " + e.message));
  }
  await page.addInitScript(() => { try { localStorage.setItem("yuseong:edu.installDone", "1"); } catch (e) {} });
}
const LS = (page) => page.evaluate(() => Object.fromEntries(Object.keys(localStorage).map((k) => [k, localStorage.getItem(k)])));

/* 아이 한 명 넣기(화면 조작): 그림·색·학교·학년·알레르기(선택)·학원(선택) */
async function addKid(page, { pic = 2, color = 3, al = [2, 5], aca = true } = {}) {
  await page.goto("/yuseong/#kid/new"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
  await page.locator(".kid-pics button").nth(pic).click();
  await page.locator(".kid-colors button").nth(color).click();
  await page.fill("#kq", SCHOOL.name.replace(/\s/g, "").slice(0, 4)); await page.waitForTimeout(400);
  await page.locator(`button.school[onclick*="pickKidSchool('${SCHOOL.code}')"]`).first().click(); await page.waitForTimeout(300);
  await page.locator(`button[onclick="pickGrade(2)"]`).click();
  for (const n of al) await page.locator(`button[onclick="pickAl(${n})"]`).click();
  if (aca && ACA) { await page.fill("#aq", ACA.n.replace(/\s/g, "").slice(0, 4)); await page.waitForTimeout(600); await page.locator(`button[onclick*="pickAca('${ACA.id}')"]`).first().click(); await page.waitForTimeout(300); }
  await page.locator("button", { hasText: "등록하기" }).click(); await page.waitForTimeout(500);
}
async function pad(page, pin) { for (const d of pin) { await page.locator(`#sheet .lp-key[aria-label="${d}"]`).click(); } }

test("208i 아이 추가 — 글자로 적는 칸 없음(검색칸만, 검색어는 저장 안 됨), 저장 모양은 허용 칸만, 이름 대신 그림+순서", async ({ page }, info) => {
  only(info); test.setTimeout(120000);
  await setup(page);
  await page.goto("/yuseong/#kid/new"); await page.waitForLoadState("networkidle");
  const inputs = await page.locator("#view input, #view textarea, #view [contenteditable]").evaluateAll((els) => els.map((e) => ({ id: e.id, type: e.type || e.tagName })));
  expect(inputs.map((x) => x.id).sort(), "아이 추가 화면의 입력칸은 학교·학원 검색칸뿐").toEqual(["aq", "kq"].filter((id) => inputs.some((x) => x.id === id)).sort());
  expect(inputs.every((x) => ["kq", "aq"].includes(x.id))).toBe(true);
  await expect(page.locator("#view")).not.toContainText("이름(별명)");
  await addKid(page);
  const s = await LS(page);
  const kids = JSON.parse(s["yuseong:edu.kids"]);
  expect(kids.length).toBe(1);
  expect(Object.keys(kids[0]).sort()).toEqual(["acas", "al", "code", "color", "grade", "gy", "id", "pic"]);
  expect(kids[0]).toMatchObject({ pic: 2, color: 3, code: SCHOOL.code, grade: 2, al: [2, 5] });
  for (const a of kids[0].acas) expect(Object.keys(a).sort(), "잠금 없으면 요일·시간 없음").toEqual(["id", "n", "r"]);
  expect(JSON.stringify(s), "검색어가 어디에도 저장되지 않음").not.toContain(SCHOOL.name.replace(/\s/g, "").slice(0, 4) + "\"");
  await page.goto("/yuseong/#my"); await page.waitForTimeout(500);
  await expect(page.locator("#view")).toContainText("🦊 첫째");
  /* 잠금 없을 때 학원 요일·시간 칸 대신 안내 */
  await page.goto(`/yuseong/#kid/${kids[0].id}`); await page.waitForTimeout(500);
  if (ACA) { await expect(page.locator(".aca-nolock").first()).toContainText("잠금 번호"); expect(await page.locator("#view select").count()).toBe(0); }
});

test("208i 옛 자료 — 이름 글자가 든 옛 아이 정보는 이름을 읽지·보여 주지 않음, 허용 밖 칸은 저장 때 버림", async ({ page }, info) => {
  only(info);
  await setup(page);
  await page.addInitScript((code) => { localStorage.setItem("yuseong:edu.kids", JSON.stringify([{ id: "k1", name: "가상아이이름", code, grade: 3, gy: 2026, color: 1, al: [1, 99], memo: "가상메모", acas: [{ id: "A1", n: "가상학원", days: [1], s: "15:00", e: "16:00" }] }])); }, SCHOOL.code);
  await page.goto("/yuseong/#my"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(500);
  await expect(page.locator("body")).not.toContainText("가상아이이름");
  const k = await page.evaluate(() => kids()[0]);
  expect(k.name).toMatch(/첫째$/); expect(k.al).toEqual([1]); expect(k.memo).toBeUndefined(); expect(k.acas[0].s, "잠금 없으면 시간 읽지 않음").toBeUndefined();
  /* 208i: 앱을 여는 것만으로 기기 안 예전 자료의 이름·메모·잠금 없는 시간이 정리됨(아이 자체는 남음) */
  const raw = JSON.parse((await LS(page))["yuseong:edu.kids"]);
  expect(raw.length).toBe(1);
  expect(JSON.stringify(raw)).not.toMatch(/가상아이이름|가상메모|15:00|"name"/);
});

test("208i 유출 — 아이 추가·알레르기·잠금 과정의 모든 요청·통계 이름·콘솔에 아이 정보 0", async ({ page }, info) => {
  only(info); test.setTimeout(180000);
  const rec = { req: [], log: [] };
  await setup(page, rec);
  await addKid(page);
  await page.goto("/yuseong/#my"); await page.waitForTimeout(500);
  await page.locator("button", { hasText: "잠금 번호 켜기" }).click(); await pad(page, "2468"); await pad(page, "2468"); await page.waitForTimeout(3000);
  const k = await page.evaluate(() => kids()[0]);
  await page.goto(`/yuseong/#kid/${k.id}`); await page.waitForTimeout(500);
  if (ACA) { await page.locator(`button[onclick="toggleAcaDay(0,2)"]`).click(); await page.selectOption('select[data-at="s"][data-i="0"]', "15:30"); await page.selectOption('select[data-at="e"][data-i="0"]', "16:40"); await page.locator("button", { hasText: "저장하기" }).click(); await page.waitForTimeout(2500); }
  await page.goto("/yuseong/#home"); await page.waitForTimeout(800);
  const gc = await page.evaluate(() => (window.__gc || []).map((o) => JSON.stringify(o)));
  const all = [...rec.req, ...gc, ...rec.log].join("\n");
  for (const w of [k.id, "[2,5]", "2,5", "15:30", "16:40", "2468", "kidsLock", "edu.kids", ACA ? ACA.id : "없음없음"]) expect(all, `요청·통계·콘솔에 ${w}`).not.toContain(w);
  expect(rec.req.filter((r) => / \{[^}]*\} \S/.test(r) && /POST/.test(r)).length, "본문 있는 요청 0").toBe(0);
  info.attach("통계 이름", { body: gc.join("\n"), contentType: "text/plain" });
});

test("208i 잠금 — 암호화 저장(평문 사본 없음)·다시 열면 잠김·틀린 번호 5번 뒤 대기·맞는 번호로 열림·요일·시간 저장·잠금 끄면 시간 지움", async ({ page }, info) => {
  only(info); test.setTimeout(180000);
  await setup(page);
  await addKid(page, { aca: true });
  await page.goto("/yuseong/#my"); await page.waitForTimeout(400);
  await page.locator("button", { hasText: "잠금 번호 켜기" }).click();
  await pad(page, "1357"); await pad(page, "9999");
  await expect(page.locator("#sheet .lp-msg")).toContainText("두 번 누른 번호가 달라요");
  await pad(page, "1357"); await pad(page, "1357"); await page.waitForTimeout(3000);
  let s = await LS(page);
  expect(s["yuseong:edu.kids"], "평문 사본 지움").toBeUndefined();
  const lock = JSON.parse(s["yuseong:edu.kidsLock"]);
  expect(Object.keys(lock).sort()).toEqual(["alg", "ct", "it", "iv", "salt", "v"]);
  expect(lock.it).toBeGreaterThanOrEqual(310000);
  /* 공개 자료 저장본(edu.data 등 학교 목록)에는 학교 코드가 원래 있으므로 빼고, 나머지 저장 칸 전부를 본다 */
  const mine = Object.entries(s).filter(([k]) => !/edu\.(data|acaData|kinData|hospData|meal|cache)/i.test(k));
  expect(JSON.stringify(mine), "저장 공간(공개 자료 제외)에 평문 학교 코드·알레르기·번호 없음").not.toMatch(new RegExp(`${SCHOOL.code}|\\[2,5\\]|1357`));
  /* 다시 열면 잠김 */
  await page.reload(); await page.waitForLoadState("networkidle"); await page.waitForTimeout(500);
  expect(await page.evaluate(() => kids().length)).toBe(0);
  await page.goto("/yuseong/#my"); await page.waitForTimeout(400);
  await expect(page.locator(".lock-card")).toContainText("아이 정보가 잠겨 있어요");
  /* 틀린 번호 5번 → 대기 */
  await page.evaluate(() => lockPad("open"));   /* 열기 판은 틀려도 닫히지 않음 → 같은 판에서 5번 */
  for (let i = 0; i < 5; i++) { await pad(page, "0000"); await expect(page.locator("#sheet .lp-msg")).toContainText(i < 4 ? `(${i + 1}/5)` : "5번 틀려서", { timeout: 15000 }); }
  await expect(page.locator("#sheet .lp-msg")).toContainText("5번 틀려서");
  expect(await page.locator("#sheet .lp-key").first().isDisabled()).toBe(true);
  expect(await page.evaluate(() => lockTry("1357")), "대기 중엔 맞는 번호도 거절").toBe("wait");
  /* 대기 끝(가상으로 시각 지남) → 맞는 번호로 열림 */
  await page.evaluate(() => { store("edu.lockUntil", String(Date.now() - 1)); closeSheet(); lockPad("open"); });
  await pad(page, "1357"); await page.waitForTimeout(3000);
  expect(await page.evaluate(() => kids().length)).toBe(1);
  /* 잠금 켠 동안만 요일·시간 저장(암호문 안) */
  if (ACA) {
    const id = await page.evaluate(() => kids()[0].id);
    await page.goto(`/yuseong/#kid/${id}`); await page.waitForTimeout(400);
    await page.locator(`button[onclick="toggleAcaDay(0,1)"]`).click(); await page.selectOption('select[data-at="s"][data-i="0"]', "17:00"); await page.selectOption('select[data-at="e"][data-i="0"]', "18:00");
    await page.locator("button", { hasText: "저장하기" }).click(); await page.waitForTimeout(2500);
    expect(await page.evaluate(() => kids()[0].acas[0])).toMatchObject({ days: [1], s: "17:00", e: "18:00" });
    expect(JSON.stringify(await LS(page))).not.toContain("17:00");
    /* 잠금 끄기 → 평문으로 돌아가되 요일·시간은 지움 */
    await page.goto("/yuseong/#my"); await page.waitForTimeout(400);
    await page.locator("button", { hasText: "잠금 끄기" }).click(); await page.waitForTimeout(800);
    s = await LS(page);
    expect(s["yuseong:edu.kidsLock"]).toBeUndefined();
    expect(s["yuseong:edu.kids"]).not.toMatch(/17:00|"days"/);
  }
});

test("208i 지우기 3종 — 아이 한 명·모두 지우기·번호 잊음, 실패하면 성공 알림 없음", async ({ page }, info) => {
  only(info); test.setTimeout(150000);
  await setup(page);
  await addKid(page, { aca: false }); await addKid(page, { pic: 0, color: 1, aca: false });
  /* 1) 한 명 — 저장 실패를 가상으로 일으키면 실패 안내 */
  let ks = await page.evaluate(() => kids().map((k) => k.id));
  await page.goto(`/yuseong/#kid/${ks[0]}`); await page.waitForTimeout(400);
  await page.evaluate(() => { window.__set = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) { if (/edu\.kids$/.test(k)) return; return window.__set.call(this, k, v); }; });
  await page.locator("button", { hasText: "삭제" }).first().click(); await page.locator("button", { hasText: "한 번 더" }).first().click();
  await expect(page.locator("#toast")).toContainText("지우지 못했어요");
  await page.evaluate(() => { Storage.prototype.setItem = window.__set; });
  await page.goto(`/yuseong/#kid/${ks[0]}`); await page.waitForTimeout(400);
  await page.locator("button", { hasText: "삭제" }).first().click(); await page.locator("button", { hasText: "한 번 더" }).first().click();
  await expect(page.locator("#toast")).toContainText("삭제했어요");
  expect(await page.evaluate(() => kids().length)).toBe(1);
  /* 2) 모두 지우기 — 실패 가상 → 실패 안내, 정상 → 지움 */
  await page.goto("/yuseong/#my"); await page.waitForTimeout(400);
  await page.evaluate(() => { window.__rm = Storage.prototype.removeItem; Storage.prototype.removeItem = function () {}; });
  await page.locator(".kid-wipe").click(); await page.locator(".kid-wipe").click();
  await expect(page.locator("#toast")).toContainText("지우지 못했어요");
  await page.evaluate(() => { Storage.prototype.removeItem = window.__rm; });
  await page.locator(".kid-wipe").click(); await page.locator(".kid-wipe").click();
  await expect(page.locator("#toast")).toContainText("모두 지웠어요");
  expect(Object.keys(await LS(page)).filter((k) => /yuseong:edu\.(kids|kidsLock)$/.test(k))).toEqual([]);
  /* 3) 번호 잊음 — 잠근 뒤 다시 열고 '잊었어요' 두 번 */
  await addKid(page, { aca: false });
  await page.goto("/yuseong/#my"); await page.waitForTimeout(300);
  await page.locator("button", { hasText: "잠금 번호 켜기" }).click(); await pad(page, "4321"); await pad(page, "4321"); await page.waitForTimeout(3000);
  await page.reload(); await page.waitForLoadState("networkidle"); await page.goto("/yuseong/#my"); await page.waitForTimeout(400);
  await page.locator("button", { hasText: "번호를 잊었어요" }).click(); await page.locator("button", { hasText: "모두 지우고 처음부터" }).click();
  await expect(page.locator("#toast")).toContainText("처음부터 다시");
  expect(Object.keys(await LS(page)).filter((k) => /yuseong:edu\.(kids|kidsLock|lockFail|lockUntil)$/.test(k))).toEqual([]);
});

test("208i 백업·옮기기 — 아이 정보·알레르기·잠금 자료는 백업 코드에 없고, 옮기기 코드는 쉼·받지도 않음", async ({ page }, info) => {
  only(info); test.setTimeout(120000);
  await setup(page);
  await addKid(page, { aca: false });
  await page.goto("/yuseong/#my"); await page.waitForTimeout(300);
  await page.locator("button", { hasText: "잠금 번호 켜기" }).click(); await pad(page, "1111"); await pad(page, "1111"); await page.waitForTimeout(3000);
  const r = await page.evaluate(() => { store("edu.region", JSON.stringify({ gu: "유성구", dong: "" })); const c = bkMake(); const b = c.slice(8).replace(/-/g, "+").replace(/_/g, "/"); const bin = atob(b + "===".slice((b.length + 3) % 4)); return { d: JSON.parse(new TextDecoder().decode(Uint8Array.from(bin, (x) => x.charCodeAt(0)))).d, move: moveCode(), off: MOVE_OFF }; });
  expect(Object.keys(r.d).sort()).toEqual(["edu.region"]);
  expect(JSON.stringify(r.d)).not.toMatch(/kids|kidsLock|edu\.al|lock/);
  expect(r.off).toBe(true); expect(r.move).toBe("");
  /* 아이 정보를 담은 옛 백업 코드·옮기기 코드는 받지 않음 */
  await page.evaluate(() => kidWipe());
  const evil = await page.evaluate((code) => { const o = { v: 1, app: "hyoforest", d: { "edu.kids": JSON.stringify([{ id: "k9", pic: 1, code }]), "edu.kidsLock": "{}", "edu.al": "[1]" } }; let b = ""; new TextEncoder().encode(JSON.stringify(o)).forEach((c) => { b += String.fromCharCode(c); }); return "HYOSUP1-" + btoa(b).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); }, SCHOOL.code);
  expect(await page.evaluate((c) => bkApply(c), evil)).toBe(0);
  const mv = await page.evaluate((code) => { let b = ""; new TextEncoder().encode(JSON.stringify({ "edu.kids": JSON.stringify([{ id: "k9", pic: 1, code }]) })).forEach((c) => { b += String.fromCharCode(c); }); return moveApply(btoa(b).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "")); }, SCHOOL.code);
  expect(mv).toBe(false);
  expect(Object.keys(await LS(page)).filter((k) => /edu\.(kids|kidsLock|al)$/.test(k))).toEqual([]);
});

test("208i 회귀 — 옛(구 구분 없는) 아이·알레르기 키는 복사하지 않음, 다른 구로 옮겨 가도 아이 정보가 복제되지 않음", async ({ page }, info) => {
  only(info);
  await setup(page);
  await page.addInitScript(() => { if (!sessionStorage.getItem("r208i")) { sessionStorage.setItem("r208i", "1"); localStorage.clear(); localStorage.setItem("edu.kids", "[{\"id\":\"k1\",\"name\":\"가상\"}]"); localStorage.setItem("edu.al", "[1]"); localStorage.setItem("edu.installDone", "1"); } });
  await page.goto("/yuseong/"); await page.waitForLoadState("networkidle");
  let s = await LS(page);
  expect(s["yuseong:edu.kids"]).toBeUndefined(); expect(s["yuseong:edu.al"]).toBeUndefined(); expect(s["yuseong:edu.installDone"]).toBe("1");
  await addKid(page, { aca: false });
  await page.goto("/djdonggu/#my"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(400);
  expect(await page.evaluate(() => kids().length), "동구에는 유성 아이가 보이지 않음").toBe(0);
  s = await LS(page);
  expect(Object.keys(s).filter((k) => /:edu\.kids$/.test(k)), "구 이름이 붙은 아이 정보는 유성구 것 하나뿐").toEqual(["yuseong:edu.kids"]);
  expect(s["edu.kids"], "예전 키는 옮기지도 자동으로 지우지도 않음(그대로 남음)").toContain("가상");
  /* '아이 정보 모두 지우기'는 5개 구·예전 키까지 지움(200f 와 같은 범위) */
  expect(await page.evaluate(() => kidWipe())).toBe(true);
  expect(Object.keys(await LS(page)).filter((k) => /(^|:)edu\.(kids|kidsLock|school|myEv|lockFail|lockUntil)$/.test(k))).toEqual([]);
});

test("208i 외부 스크립트 — 홈·마이·아이 추가 화면의 스크립트는 같은 곳(+통계)뿐", async ({ page }, info) => {
  only(info);
  await setup(page);
  for (const h of ["#home", "#my", "#kid/new", "#privacy"]) {
    await page.goto("/yuseong/" + h); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
    const ext = await page.evaluate(() => [...document.scripts].map((s) => s.src).filter((u) => u && new URL(u).origin !== location.origin && !/^https:\/\/gc\.zgo\.at\//.test(u)));
    expect(ext, h).toEqual([]);
  }
});

test("208i 화면·처리방침 안내 — 저장 위치·운영자는 못 봄·같은 휴대폰 사용자·지우는 법·잠금 권장·알레르기 참고용", async ({ page }, info) => {
  only(info);
  await setup(page);
  await page.goto("/yuseong/#my"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
  const my = await page.locator(".lock-card").innerText();
  for (const w of ["이 휴대폰 브라우저 안에만", "서버로 보내거나 저장하지 않아요", "같은 휴대폰을 쓰는 다른 사람", "잠금 번호를 켜 두기를 권해요", "아이 정보 모두 지우기"]) expect(my, w).toContain(w);
  await page.goto("/yuseong/#privacy"); await page.waitForTimeout(400);
  const t = await page.locator("#view").innerText();
  for (const w of ["서버로 보내거나 저장하지 않아요", "이 휴대폰 브라우저 안에만", "같은 휴대폰을 쓰는 다른 사람", "잠금 번호", "아이 정보 모두 지우기", "참고용이며 안전을 보증하지 않아요", "AES-GCM"]) expect(t, w).toContain(w);
  expect(t, "219 확정: 시행일 채움").toContain("2026년 12월 14일부터 적용해요"); expect(t, "219 확정: 노란 확인 칸 없음").not.toContain("〔");
});

test("208i 계속 쉬는 기능 — 내 일정(자유 글)·옮기기 코드: 화면·단추·#move 받기 없음 (5개 구)", async ({ page }, info) => {
  only(info); test.setTimeout(120000);
  await setup(page);
  for (const g of ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"]) {
    await page.addInitScript((gg) => { try { localStorage.setItem(gg + ":edu.installDone", "1"); } catch (e) {} }, g);
    await page.goto(`/${g}/#home`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
    expect(await page.locator("#view [onclick*=\"myev/new\"]").count(), `${g} 내 일정 추가 단추`).toBe(0);
    for (const h of ["#myev/new", "#myev/m1"]) {
      await page.goto(`/${g}/?t=${encodeURIComponent(h)}${h}`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
      expect(await page.locator("#view input, #view textarea").count(), `${g} ${h} 입력칸`).toBe(0);
    }
    const mv = Buffer.from(JSON.stringify({ "edu.kids": JSON.stringify([{ id: "z9", pic: 1 }]) })).toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
    await page.goto(`/${g}/?t=mv#move=${mv}`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(400);
    const r = await page.evaluate(() => ({ hash: location.hash, k: localStorage.getItem(NS + "edu.kids"), code: moveCode() }));
    expect(r.hash, `${g} 주소의 옮기기 코드 지움`).not.toContain("move=");
    expect(r.k, `${g} 옮기기 적용 안 됨`).toBeNull();
    expect(r.code, `${g} 옮기기 코드 만들기`).toBe("");
    await page.evaluate(() => { try { openInstall(); } catch (e) {} }); await page.waitForTimeout(300);
    expect(await page.locator("body").innerText(), `${g} 설치 창 옮기기`).not.toContain("옮기기 코드");
  }
});

/* ───── 208i 보완(HYO-033 피트·제미나이 필수) ───── */
test("208i 보완 — 캘린더 파일(.ics) 내보내기 꺼짐: 단추 없음·함수도 아무것도 만들지 않음", async ({ page }, info) => {
  only(info); test.setTimeout(120000);
  await setup(page);
  await addKid(page);
  await page.goto("/yuseong/#my"); await page.waitForTimeout(300);
  await page.locator("button", { hasText: "잠금 번호 켜기" }).click(); await pad(page, "1212"); await pad(page, "1212"); await page.waitForTimeout(3000);
  const id = await page.evaluate(() => kids()[0].id);
  await page.goto(`/yuseong/#kid/${id}`); await page.waitForTimeout(400);
  await expect(page.locator("#view")).not.toContainText("캘린더에도 넣기");
  let dl = 0; page.on("download", () => dl++);
  await page.evaluate(() => { const b = []; const o = URL.createObjectURL; URL.createObjectURL = (x) => { b.push(x); return o(x); }; window.__blobs = b; if (kidForm && kidForm.acas[0]) { kidForm.acas[0].days = [1]; kidForm.acas[0].s = "15:00"; kidForm.acas[0].e = "16:00"; } acaToCalendar(0); });
  await page.waitForTimeout(500);
  expect(dl).toBe(0); expect(await page.evaluate(() => window.__blobs.length)).toBe(0);
});

test("208i 보완 — 잠금 켜기·끄기 중 저장 실패면 이전 상태로 되돌림(암호문·평문이 같이 남지 않음, 다시 열어도 같음)", async ({ page }, info) => {
  only(info); test.setTimeout(150000);
  await setup(page);
  await addKid(page, { aca: false });
  /* 켜기: 평문 지우기가 실패하도록 → 잠금 없음·평문 그대로 */
  const r1 = await page.evaluate(async () => { const rm = Storage.prototype.removeItem; Storage.prototype.removeItem = function (k) { if (/edu\.kids$/.test(k)) return; return rm.call(this, k); };
    const ok = await lockSet("3434"); Storage.prototype.removeItem = rm; return ok; });
  expect(r1).toBe(false);
  await page.reload(); await page.waitForLoadState("networkidle");
  let s = await LS(page); expect(s["yuseong:edu.kidsLock"], "실패한 켜기: 암호문 없음").toBeUndefined(); expect(s["yuseong:edu.kids"], "평문 그대로").toBeTruthy();
  /* 정상 켜기 */
  expect(await page.evaluate(() => lockSet("3434"))).toBe(true);
  /* 끄기: 암호문 지우기가 실패하도록 → 평문을 다시 지우고 잠금 유지 */
  const r2 = await page.evaluate(async () => { const rm = Storage.prototype.removeItem; Storage.prototype.removeItem = function (k) { if (/edu\.kidsLock$/.test(k)) return; return rm.call(this, k); };
    const ok = await lockOff(); Storage.prototype.removeItem = rm; return ok; });
  expect(r2).toBe(false);
  /* 끄기: 평문 쓰기가 실패하도록 */
  const r3 = await page.evaluate(async () => { const st = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) { if (/edu\.kids$/.test(k)) throw new Error("가상 실패"); return st.call(this, k, v); };
    const ok = await lockOff(); Storage.prototype.setItem = st; return ok; });
  expect(r3).toBe(false);
  await page.reload(); await page.waitForLoadState("networkidle");
  s = await LS(page); expect(s["yuseong:edu.kidsLock"], "실패한 끄기: 잠금 유지").toBeTruthy(); expect(s["yuseong:edu.kids"], "실패한 끄기: 평문 남지 않음").toBeUndefined();
});

test("208i 보완 — 자동 다시 잠김(화면 벗어남·5분 무동작)·'지금 잠그기'는 고치던 값도 비움·틀린 횟수는 새로 고침에도 유지", async ({ page }, info) => {
  only(info); test.setTimeout(150000);
  await setup(page);
  await addKid(page, { aca: false });
  await page.evaluate(() => lockSet("5656"));
  /* 틀린 횟수 유지 */
  await page.reload(); await page.waitForLoadState("networkidle");
  await page.evaluate(async () => { await lockTry("0000"); await lockTry("0001"); });
  await page.reload(); await page.waitForLoadState("networkidle");
  expect(await page.evaluate(() => store("edu.lockFail")), "틀린 횟수 새로 고침에도 남음").toBe("2");
  /* 열기 → 화면 벗어남 → 잠김 */
  expect(await page.evaluate(() => lockTry("5656"))).toBe(true);
  await page.goto(`/yuseong/#kid/${await page.evaluate(() => kids()[0].id)}`); await page.waitForTimeout(300);
  expect(await page.evaluate(() => !!kidForm)).toBe(true);
  await page.evaluate(() => { Object.defineProperty(document, "visibilityState", { value: "hidden", configurable: true }); document.dispatchEvent(new Event("visibilitychange")); });
  expect(await page.evaluate(() => ({ open: lockOpen(), mem: KIDS_MEM, form: kidForm })), "화면 벗어나면 잠김·메모리 비움").toEqual({ open: false, mem: null, form: null });
  await page.evaluate(() => { delete document.visibilityState; });
  /* '지금 잠그기'도 고치던 값 비움 */
  expect(await page.evaluate(() => lockTry("5656"))).toBe(true);
  await page.goto(`/yuseong/#kid/${await page.evaluate(() => kids()[0].id)}`); await page.waitForTimeout(300);
  expect(await page.evaluate(() => { lockClose(); return { open: lockOpen(), form: kidForm }; })).toEqual({ open: false, form: null });
  /* 5분 무동작 → 잠김(시계 앞당김) */
  await page.clock.install();
  expect(await page.evaluate(() => lockTry("5656"))).toBe(true);
  await page.clock.fastForward(5 * 60 * 1000 + 1000);
  expect(await page.evaluate(() => lockOpen()), "5분 무동작 뒤 잠김").toBe(false);
});

test("208i 보완 — 통계 격리 틀은 저장 칸·화면에 닿지 못함, 문의하기·서비스워커 저장본·주소에 아이 정보 0", async ({ page, context }, info) => {
  only(info); test.setTimeout(150000);
  const rec = { req: [], log: [] };
  await setup(page, rec);
  await addKid(page);
  const k = await page.evaluate(() => kids()[0]);
  /* 검색 글자가 주소에 남지 않음 */
  expect(await page.evaluate(() => location.href)).not.toContain(encodeURIComponent(SCHOOL.name.slice(0, 2)));
  /* 통계 틀 */
  await page.goto("/yuseong/#home"); await page.waitForTimeout(1500);
  const fr = page.frames().find((f) => f !== page.mainFrame() && f.url() === "about:srcdoc");
  expect(fr, "통계 틀 있음").toBeTruthy();
  const inside = await fr.evaluate(() => { const r = {}; try { r.ls = localStorage; } catch (e) { r.ls = "막힘"; } try { r.parentLs = parent.localStorage.length; } catch (e) { r.parentLs = "막힘"; } try { r.parentDoc = parent.document.title; } catch (e) { r.parentDoc = "막힘"; } return r; });
  expect(inside).toEqual({ ls: null, parentLs: "막힘", parentDoc: "막힘" });
  /* 문의하기: 마이 화면 링크 주소·보낸 본문에 아이 정보 없음 */
  await page.goto("/yuseong/#my"); await page.waitForTimeout(400);
  const hrefs = await page.evaluate(() => [...document.querySelectorAll("a[href*='inquiry'],[onclick*='inquiry']")].map((a) => a.getAttribute("href") || a.getAttribute("onclick")).join(" "));
  let body = "";
  await page.route(/\/api\/inquiry/, (r) => { body = r.request().postData() || ""; r.fulfill({ status: 200, contentType: "application/json", body: '{"ok":true,"ticket":1}' }); });
  await page.goto(`/inquiry/?kind=use&gu=${encodeURIComponent("유성구")}&screen=${encodeURIComponent("마이")}`); await page.waitForLoadState("networkidle");
  await page.fill("#body", "가상 문의 글입니다"); await page.locator("#send").click(); await page.waitForTimeout(800);
  expect(body, "문의가 실제로 보내짐(가로챔)").toContain("가상 문의 글");
  /* 서비스워커 저장본 */
  const cached = await page.evaluate(async () => { let t = ""; for (const n of await caches.keys()) { const c = await caches.open(n); for (const q of await c.keys()) { t += q.url + "\n"; try { const r = await c.match(q); const ct = r.headers.get("content-type") || ""; if (/json|text|javascript/.test(ct)) t += (await r.text()).slice(0, 200000); } catch (e) {} } } return t; });
  const all = [hrefs, body, cached, ...rec.req].join("\n");
  for (const w of [k.id, "\"al\":[2,5]", ACA ? `"id":"${ACA.id}","n"` : "없음없음"]) expect(all, w)   /* 앱 코드 안의 키 이름(edu.kids)은 값이 아니므로 제외 */.not.toContain(w);
});

/* ───── 208i 보완 2(피트 HYO-034, 3AI 재검수 횟수 끝 — 클로드 자체 시험만) ───── */
test("208i 보완2 — 자동 잠김은 홈 화면 표시도 숨김·잠금 켠 직후부터 5분 타이머·전환 실패로 둘 다 남아도 열 때 평문 지움·들어온 곳은 도메인만", async ({ page }, info) => {
  only(info); test.setTimeout(150000);
  await setup(page);
  await addKid(page, { aca: false });
  await page.clock.install();
  await page.goto("/yuseong/#home"); await page.waitForLoadState("networkidle");
  expect(await page.evaluate(() => lockSet("7878"))).toBe(true);
  await page.goto("/yuseong/#home"); await page.waitForTimeout(300);
  /* 잠금 켠 직후 아무것도 안 해도 5분 뒤 잠김 */
  await page.clock.fastForward(5 * 60 * 1000 + 1000);
  expect(await page.evaluate(() => lockOpen()), "켠 직후 무동작 5분").toBe(false);
  await expect(page.locator("#view")).toContainText("잠김");
  /* 홈에서 열고 → 화면 벗어남 → 홈 화면이 잠김 표시로 바뀜 */
  expect(await page.evaluate(() => lockTry("7878"))).toBe(true);
  await page.evaluate(() => render()); await page.waitForTimeout(200);
  await expect(page.locator("#view")).not.toContainText("우리 아이 정보 잠김");
  await page.evaluate(() => { Object.defineProperty(document, "visibilityState", { value: "hidden", configurable: true }); document.dispatchEvent(new Event("visibilitychange")); delete document.visibilityState; });
  await expect(page.locator("#view")).toContainText("우리 아이 정보 잠김");
  /* 끄기 중 두 삭제 모두 실패 → 평문·암호문 공존 → 다시 열면 평문 지움(암호문만 남음) */
  expect(await page.evaluate(() => lockTry("7878"))).toBe(true);
  const r = await page.evaluate(async () => { const rm = Storage.prototype.removeItem; Storage.prototype.removeItem = function () {}; const ok = await lockOff(); Storage.prototype.removeItem = rm; return { ok, both: !!localStorage.getItem(NS + "edu.kids") && !!localStorage.getItem(NS + "edu.kidsLock") }; });
  expect(r).toEqual({ ok: false, both: true });
  await page.reload(); await page.waitForLoadState("networkidle");
  const s = await LS(page);
  expect(s["yuseong:edu.kids"], "다시 열면 남은 평문 지움").toBeUndefined(); expect(s["yuseong:edu.kidsLock"]).toBeTruthy();
  /* 들어온 곳: 도메인만 */
  const ref = await page.evaluate(() => { Object.defineProperty(document, "referrer", { value: "https://search.example.com/q?x=%EA%B0%80%EC%83%81", configurable: true }); GC_READY = false; GC_Q.length = 0; GC_PROXY.count({ path: "/home", title: "t" }); return GC_Q[0] && GC_Q[0].m; });   /* 256 v05: 대기열 칸이 { m, undo } 꼴로 바뀜 */
  expect(ref).toEqual({ path: "/home", title: "t", referrer: "https://search.example.com/" });
});

/* ───── 208i-p 처리방침(대표 결정 91cfd7 · 217 v02 · 218 v02) ───── */
test("208i-p 처리방침 — 운영 주체 확인 칸·5번 위탁/국외 이전 세부·바깥 링크·8번 거부 방법, 219 확정판(성명·시행일 채움, 초안 띠·법률 확인 중 표시 없음)", async ({ page }, info) => {
  only(info);
  await setup(page);
  for (const g of ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"]) {
    await page.goto(`/${g}/#privacy`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
    const t = await page.locator("#view").innerText();
    for (const w of ["개인 이준식", "개인정보 보호책임자: 운영자 이준식 본인", "hyoforest.kr@gmail.com",
      "Cloudflare, Inc.(미국)", "북아메리카 동부(Cloudflare 지역 표기: 동부 북아메리카)", "180일", "1일 뒤 삭제 대상", "'문의하기'를 쓰지 않으면",
      "GoatCounter", "아일랜드", "핀란드/독일", "최대 8시간", "GitHub, Inc.(미국", "Google LLC(미국", "GoatCounter·GitHub·Google로 가지 않아요",
      "그 사이트의 처리방침을 따라요", "저장 거부 방법", "gc.zgo.at", "막아도 효숲은 그대로 쓸 수 있어요", "2026년 12월 14일부터 적용해요"]) expect(t, `${g} ${w}`).toContain(w);
    for (const w of ["〔저장 지역〕", "〔운영 회사·국가〕", "〔국외 이전 세부", "〔저장 거부 방법 안내 문구 확인〕", "곁나루 개인정보 담당", "〔", "초안", "법률 확인 중"]) expect(t, `${g} ${w}`).not.toContain(w);
  }
});

test("208i-p 처리방침 8번 확인 — 통계 스크립트(gc.zgo.at)를 막아도 효숲 홈·학교·학원·마이·아이 추가가 열림", async ({ page }, info) => {
  only(info);
  const errs = []; page.on("pageerror", (e) => errs.push(e.message));
  await page.route(/gc\.zgo\.at|goatcounter/, (r) => r.abort());
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  await page.addInitScript(() => { try { localStorage.setItem("yuseong:edu.installDone", "1"); } catch (e) {} });
  for (const h of ["#home", "#schools", "#acas", "#my", "#kid/new"]) {
    await page.goto("/yuseong/" + h); await page.waitForLoadState("networkidle"); await page.waitForTimeout(400);
    expect((await page.locator("#view").innerText()).length, h).toBeGreaterThan(20);
  }
  expect(errs).toEqual([]);
});

/* ───── 대표 갤럭시 확인(52385a·0225c2·95bd80) 가벼움 3건 ───── */
test("가벼움1 — 캘린더 기능을 끈 뒤 '캘린더에 추가' 안내 문구가 어느 화면에도 없음", async ({ page }, info) => {
  only(info);
  await setup(page);
  await addKid(page);
  const id = await page.evaluate(() => kids()[0].id);
  for (const h of ["#kid/new", `#kid/${id}`, "#acas", "#my", "#home"]) {
    await page.goto("/yuseong/" + h); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
    const t = await page.locator("body").innerText();
    expect(t, h).not.toMatch(/캘린더에 추가|캘린더가 수업|캘린더에서 예전 일정/);
  }
  if (ACA) { await page.goto(`/yuseong/#aca/${ACA.id}`); await page.waitForTimeout(500); expect(await page.locator("body").innerText()).not.toMatch(/캘린더에 추가|캘린더가 수업/); }
  const src = await (await page.request.get("/yuseong/")).text();
  expect(src).not.toMatch(/캘린더에 추가<\/b>를 누르면/);
});

test("가벼움2 — 글자 300%에서 '홈으로' 단추가 낱말 중간('홈으 / 로')에서 끊기지 않음", async ({ page }, info) => {
  only(info);
  await setup(page);
  await page.goto("/yuseong/#hosp"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(400);
  const has = await page.locator(".soon-frame .actions button").count();
  if (!has) { await page.evaluate(() => viewSoon("hosp")); }
  await page.evaluate(() => { const els = [...document.querySelectorAll("body *")], px = els.map((e) => parseFloat(getComputedStyle(e).fontSize)); els.forEach((e, i) => { e.style.fontSize = px[i] * 3 + "px"; }); });
  const r = await page.evaluate(() => [...document.querySelectorAll(".soon-frame .actions button, #view .btn")].filter((b) => /^(홈으로|동네 병원)$/.test(b.textContent.trim())).map((b) => {
    const rg = document.createRange(); rg.selectNodeContents(b); const lines = new Set([...rg.getClientRects()].map((x) => Math.round(x.top))).size;
    return { t: b.textContent.trim(), wb: getComputedStyle(b).wordBreak, lines }; }));
  expect(r.length, "단추 찾음").toBeGreaterThan(0);
  for (const x of r) { expect(x.wb, x.t).toBe("keep-all"); if (x.t === "홈으로") expect(x.lines, "홈으로 한 줄").toBe(1); }
});

test("가벼움3 — 잠긴 마이 화면에는 '0/5명'·'아직 등록한 아이가 없어요'가 없고 '잠겨 있어요'만, 열면 다시 보임", async ({ page }, info) => {
  only(info);
  await setup(page);
  await addKid(page, { aca: false });
  await page.evaluate(() => lockSet("2580"));
  await page.reload(); await page.waitForLoadState("networkidle");
  await page.goto("/yuseong/#my"); await page.waitForTimeout(400);
  const t = await page.locator("#view").innerText();
  expect(t).toContain("아이 정보가 잠겨 있어요");
  expect(t).not.toMatch(/\d\/5명|아직 등록한 아이가 없어요|\+ 아이 추가/);
  expect(await page.evaluate(() => lockTry("2580"))).toBe(true);
  await page.evaluate(() => render()); await page.waitForTimeout(200);
  const t2 = await page.locator("#view").innerText();
  expect(t2).toContain("1/5명"); expect(t2).toContain("첫째");
});

/* ───── HYO-035(피트 필수 안전): 평문·암호문이 함께 남고 평문 삭제가 계속 실패할 때 ───── */
test("HYO-035 — 남은 평문을 계속 못 지워도 화면은 암호문만 쓰고, 경고·'모두 지우기' 안내, 지우기 실패도 실패 안내", async ({ page }, info) => {
  only(info); test.setTimeout(150000);
  await setup(page);
  await addKid(page, { aca: false });
  await page.evaluate(() => lockSet("1470"));
  /* 평문 사본을 다른 값(학년 5)으로 심고, 이후 모든 '아이 정보 지우기'가 실패하도록(removeItem 무시·setItem 예외) */
  await page.evaluate(() => localStorage.setItem(NS + "edu.kids", JSON.stringify([{ id: "kLEFT", pic: 4, color: 1, code: "", grade: 5, gy: 2026, al: [9], acas: [] }])));
  await page.addInitScript(() => { const rm = Storage.prototype.removeItem, st = Storage.prototype.setItem;
    Storage.prototype.removeItem = function (k) { if (/edu\.(kids|kidsLock)$/.test(k)) return; return rm.call(this, k); };
    Storage.prototype.setItem = function (k, v) { if (/edu\.kids$/.test(k)) throw new Error("가상 실패"); return st.call(this, k, v); }; });
  await page.reload(); await page.waitForLoadState("networkidle");
  expect(await page.evaluate(() => ({ left: kidLeftover(), flag: KID_LEFTOVER, kids: kids().length })), "남음 감지·잠긴 동안 아무것도 안 읽음").toEqual({ left: true, flag: true, kids: 0 });
  await expect(page.locator("#toast")).toContainText("안전하게 정리하지 못했어요", { timeout: 6000 });
  await page.goto("/yuseong/#my"); await page.waitForTimeout(400);
  await expect(page.locator(".kid-leftover")).toContainText("'모두 지우기'를 눌러 주세요");
  await expect(page.locator(".kid-wipe")).toBeVisible();
  /* 열어도 쓰는 것은 암호문 값(학년 2)뿐, 평문(kLEFT·학년 5·알레르기 9)은 안 쓰임 */
  expect(await page.evaluate(() => lockTry("1470"))).toBe(true);
  const k = await page.evaluate(() => kids());
  expect(k.map((x) => x.id)).not.toContain("kLEFT"); expect(k[0].grade).toBe(2); expect(k[0].al).toEqual([2, 5]);
  await page.evaluate(() => render()); await page.waitForTimeout(200);
  await expect(page.locator(".kid-leftover")).toBeVisible();
  /* 모두 지우기도 실패 → 실패 안내(성공 알림 없음) */
  await page.locator(".kid-wipe").click(); await page.locator(".kid-wipe").click();
  await expect(page.locator("#toast")).toContainText("지우지 못했어요");
});

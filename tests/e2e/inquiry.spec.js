// 아이랑 문의하기 A안(Pages Functions + D1) 자동 검사 v01후보 (2026-11-09)
// 시험 서버: tools/qa/pages_dev.mjs (8791) — 메모리 저장, 운영·Cloudflare 계정과 무관. 모든 문의는 [가상].
// 058 재시험에서 나온 문제(도배·개인정보·한글 길이·이메일 형식·없는 번호·100건 제한·보관 기간)를 각각 확인한다.
const { test, expect } = require("@playwright/test");
const B = "http://127.0.0.1:8791";
let n = 0;
const ip = (tag) => `10.${Math.floor(Math.random() * 250)}.${Math.floor(Math.random() * 250)}.${(++n % 250) + 1}-${tag}`;
const tag = () => `[가상-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}]`;
async function post(request, data, { origin = B, who } = {}) {
  const r = await request.post(`${B}/api/inquiry`, { data, headers: { origin, "x-test-ip": who || ip("api") } });
  return { status: r.status(), body: await r.json() };
}
const PW = "test-password-가상-1234";   // tools/qa/pages_dev.mjs 의 시험용 가상 비밀번호(운영 아님)
async function adminCtx(browser) {   // v02: 비밀번호 로그인(카드 없는 무료 방식)
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, locale: "ko-KR" });
  const r = await ctx.request.post(`${B}/api/inquiry/login`, { data: { password: PW }, headers: { origin: B, "x-test-ip": ip("login") } });
  if (r.status() !== 200) throw new Error("시험 로그인 실패 " + r.status());
  return ctx;
}
const only390 = (info) => test.skip(info.project.name !== "폰390", "관리자·서버 검사는 폰390에서 한 번만");

test.beforeEach(async ({ page }) => { await page.route(/fonts\.(googleapis|gstatic)\.com|goatcounter|gc\.zgo\.at/, (r) => r.abort()); });

// ── 이용자 화면 ──
test("입구 '문의하기' → 문의 화면으로 이동", async ({ page }) => {
  await page.goto("/entry/");
  await expect(page.locator("#btn-contact")).toHaveAttribute("href", "../inquiry/");
  const m = await page.locator("#btn-contact").evaluate((e) => ({ h: e.getBoundingClientRect().height, cut: e.scrollWidth > e.clientWidth + 1 }));
  expect(m.h).toBeLessThanOrEqual(50); expect(m.cut).toBe(false);
});

for (const [k, label, must] of [["fix", "정보 수정·오류 신고", "틀린 내용:"], ["use", "이용 문의", ""], ["ad", "광고·제휴 문의", "업체명:"]]) {
  test(`화면에서 접수: ${label}`, async ({ page }) => {
    await page.setExtraHTTPHeaders({ "x-test-ip": ip(k) });
    await page.goto(`${B}/inquiry/`);
    await expect(page.locator(".warn")).toHaveText("아이 이름·학교·학원·알레르기 같은 아이 정보는 적지 말아 주세요. 앱의 '우리 아이'에 고른 정보는 문의에 자동으로 붙지 않아요.");   /* 208i(피트 HYO-033) */
    await page.locator(`input[name=kind][value=${k}]`).check();
    if (must) await expect(page.locator("#body")).toHaveValue(new RegExp(must));
    await page.locator("#body").fill(`${tag()} ${label} 시험`);
    await page.locator("#send").click();
    await expect(page.locator(".done")).toContainText("문의가 접수됐어요");
    await expect(page.locator(".done .num")).toHaveText(/접수 번호 \d+/);
    const sx = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
    expect(sx, "가로 밀림").toBe(false);
  });
}

test("오류 신고 주소로 열면 구·화면이 미리 채워짐", async ({ page }) => {
  await page.goto(`${B}/inquiry/?kind=fix&gu=${encodeURIComponent("유성")}&screen=${encodeURIComponent("학원 상세")}`);
  await expect(page.locator("input[value=fix]")).toBeChecked();
  await expect(page.locator("#body")).toHaveValue(/^구·화면: 유성 \/ 학원 상세\n틀린 내용:/);
  await page.locator("#send").click();   // 양식만 있고 내용을 안 적으면 안 보냄
  await expect(page.locator("#err")).toHaveText("문의 내용을 적어 주세요.");
});

test("입력 오류 안내: 유형 없음 · 전화번호 · 이메일 칸 없음(132)", async ({ page }) => {
  await page.setExtraHTTPHeaders({ "x-test-ip": ip("err") });
  await page.goto(`${B}/inquiry/`);
  await expect(page.locator("#body"), "유형 고르기 전엔 칸이 접혀 있음").toBeHidden();
  await page.locator("#send").click();
  await expect(page.locator("#err")).toHaveText("문의 유형을 골라 주세요.");
  await page.locator("input[value=use]").check();
  await expect(page.locator("#body"), "유형을 고르면 칸이 펼쳐짐").toBeVisible();
  await expect(page.locator("#pickfirst"), "유형을 고르면 '칸이 나와요' 안내는 사라짐").toBeHidden();
  await page.locator("#body").fill("[가상] 연락 주세요 010-0000-0000");
  await page.locator("#send").click();
  await expect(page.locator("#err")).toContainText("전화번호는 지워 주세요");
  await expect(page.locator("#reply, input[type=email]"), "132: 회신 이메일 칸 없음").toHaveCount(0);
  await expect(page.locator("#guide")).toContainText("개인정보는 적지 말아 주세요");
  await page.locator("input[value=ad]").check();
  expect(await page.locator("#body").inputValue(), "132: 제휴 양식에 연락처 칸 없음").not.toContain("연락처");
});

// ── 서버 검사(058 문제 보완 확인) ──
test("서버: 한글 2000자 접수 · 2001자 거절 · 이메일 무시 · 주민번호 · 제휴도 전화번호 거절(132)", async ({ request }, info) => {
  only390(info);
  expect((await post(request, { kind: "use", body: "가".repeat(2000) })).status, "한글 2000자").toBe(200);
  expect((await post(request, { kind: "use", body: "가".repeat(2001) })).status).toBe(400);
  expect((await post(request, { kind: "use", body: "[가상]", reply: "이메일아님" })).status, "132: 회신 칸 값은 검사 없이 버림").toBe(200);
  expect((await post(request, { kind: "use", body: "[가상]", reply: "test@example.com" })).status).toBe(200);
  expect((await post(request, { kind: "fix", body: "[가상] 900101-1234567" })).body.msg).toContain("주민등록번호");
  expect((await post(request, { kind: "ad", body: "[가상] 담당 010-0000-0000" })).status, "132: 제휴도 전화번호 거절").toBe(400);
  expect((await post(request, { kind: "기타", body: "x" })).status).toBe(400);
  expect((await post(request, { kind: "use", body: "   " })).status).toBe(400);
  expect((await post(request, { kind: "use", body: "x" }, { origin: "https://evil.example" })).status, "다른 사이트에서 보냄").toBe(403);
  const big = await request.post(`${B}/api/inquiry`, { data: { kind: "use", body: "a".repeat(40000) }, headers: { origin: B, "x-test-ip": ip("big") } });
  expect(big.status()).toBe(413);
});

test("서버: 도배 막기 — 같은 기기 10분에 5건까지", async ({ request }, info) => {
  only390(info);
  const who = ip("flood"), codes = [];
  for (let i = 0; i < 8; i++) codes.push((await post(request, { kind: "use", body: `[가상] 도배 ${i}` }, { who })).status);
  expect(codes.slice(0, 5)).toEqual([200, 200, 200, 200, 200]);
  expect(codes.slice(5)).toEqual([429, 429, 429]);
  expect((await post(request, { kind: "use", body: "[가상] 다른 기기" })).status, "다른 기기는 영향 없음").toBe(200);
});

test("서버: 로봇용 숨은 칸이 채워지면 저장하지 않음", async ({ request, browser }, info) => {
  only390(info);
  const t = tag();
  expect((await post(request, { kind: "use", body: `${t} 로봇`, website: "http://spam" })).body.ticket).toBe(0);
  const ctx = await adminCtx(browser);
  const d = await (await ctx.request.get(`${B}/api/inquiry/admin`)).json();
  expect(d.items.some((x) => x.body.includes(t))).toBe(false);
  await ctx.close();
});

// ── 관리자 ──
test("관리자: 로그인 없음·틀린 비밀번호·위조·만료 쿠키 차단, 5번 틀리면 잠김, 로그아웃", async ({ browser, request }, info) => {
  only390(info);
  expect((await request.get(`${B}/api/inquiry/admin`)).status(), "로그인 없음").toBe(401);
  const who = ip("brute"), login = (pw, o = B) => request.post(`${B}/api/inquiry/login`, { data: { password: pw }, headers: { origin: o, "x-test-ip": who } });
  expect((await login(PW, "https://evil.example")).status(), "다른 사이트에서 로그인").toBe(403);
  const codes = []; for (let i = 0; i < 6; i++) codes.push((await login("틀린비밀번호-" + i)).status());
  expect(codes.slice(0, 5)).toEqual([401, 401, 401, 401, 401]);
  expect(codes[5], "5번 틀린 뒤 잠김").toBe(429);
  expect((await login(PW)).status(), "잠긴 동안엔 맞는 비밀번호도 거절").toBe(429);
  for (const [name, v] of [["위조", `${Date.now() + 3600000}.${"0".repeat(64)}`], ["만료", `${Date.now() - 1000}.${"a".repeat(64)}`], ["형식 틀림", "abc"]]) {
    const ctx = await browser.newContext(); await ctx.addCookies([{ name: "airang_admin", value: v, url: B }]);
    expect((await ctx.request.get(`${B}/api/inquiry/admin`)).status(), name + " 쿠키").toBe(401);
    await ctx.close();
  }
  // 화면: 로그인 전엔 비밀번호 칸만, 로그인 → 접수함 → 로그아웃 → 다시 비밀번호 칸
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, locale: "ko-KR" });
  await ctx.setExtraHTTPHeaders({ "x-test-ip": ip("ui") });
  const page = await ctx.newPage(); await page.goto(`${B}/inquiry/admin/`);
  await expect(page.locator("#pw")).toBeVisible();
  await expect(page.locator("#today")).toBeHidden();
  await expect(page.locator(".item")).toHaveCount(0);
  await page.locator("#pw").fill("틀린비밀번호"); await page.locator("#login button").click();
  await expect(page.locator("#lerr")).toHaveText("비밀번호가 맞지 않아요.");
  await page.locator("#pw").fill("  " + PW + " "); await page.locator("#login button").click();   // 앞뒤 빈칸이 붙어도 로그인(메모장 복사 실수 대비)
  await expect(page.locator("#today")).toBeVisible();
  await expect(page.locator("#logout")).toBeVisible();
  const ck = (await ctx.cookies()).find((c) => c.name === "airang_admin");
  expect(ck && ck.httpOnly, "쿠키는 화면 스크립트가 못 읽음(HttpOnly)").toBe(true);
  expect(ck.sameSite).toBe("Strict");
  await page.locator("#logout").click();
  await expect(page.locator("#pw")).toBeVisible();
  expect((await ctx.request.get(`${B}/api/inquiry/admin`)).status(), "로그아웃 뒤 차단").toBe(401);
  await ctx.close();
});

test("관리자: 새 문의 → 처리 중 → 완료, 필터·삭제·없는 번호", async ({ browser, request }, info) => {
  only390(info);
  const t = tag();
  const { body: { ticket } } = await post(request, { kind: "fix", body: `${t} <script>alert(1)</script> 상태 시험`, reply: "parent@example.com", gu: "유성", screen: "학원 상세" });
  const ctx = await adminCtx(browser); const page = await ctx.newPage();
  page.on("dialog", (d) => { throw new Error("대화상자 뜸: " + d.message()); });
  await page.goto(`${B}/inquiry/admin/`);
  await expect(page.locator('.tab.on'), "처음엔 '새 문의'부터").toHaveAttribute("data-s", "새 문의");
  expect(+(await page.locator("#newN").textContent()), "새 문의 건수 표시").toBeGreaterThan(0);
  const first = await page.evaluate(() => [document.querySelector("#today").getBoundingClientRect().top, document.querySelector("#list").getBoundingClientRect().top]);
  expect(first[0], "새 문의 건수가 목록보다 위").toBeLessThan(first[1]);
  const card = page.locator(`.item[data-id="${ticket}"]`);
  await expect(card).toBeVisible();
  await page.locator('.tab[data-s=""]').click();
  await expect(page.locator('.tab.on')).toHaveAttribute("data-s", "");   // '전체' 목록이 다 그려진 뒤 조작
  await expect(card).toContainText("<script>alert(1)</script>");        // 글자로만 보임
  expect(await card.locator("script").count()).toBe(0);
  await expect(card.locator(".meta")).toContainText("보낸 화면: 유성 / 학원 상세");
  await expect(card.locator('.meta a[href^="mailto:"]'), "132: 이메일을 보내도 저장 안 됨 → 답장 링크 없음").toHaveCount(0);
  await expect(card.locator(".meta"), "140: 새 문의는 '회신 없음(개인정보 받지 않음)'").toContainText("회신 없음(개인정보 받지 않음)");
  await expect(card.locator(".meta"), "140: 옛 문구 '회신 주소: 없음' 안 씀").not.toContainText("회신 주소: 없음");
  for (const s of ["처리 중", "완료"]) {
    await card.locator("select").selectOption(s); await card.locator(".save").click();
    await expect(page.locator("#toast")).toContainText(`#${ticket} 상태를 저장했어요`);
    await expect(card.locator(".pill").nth(1)).toHaveText(s);
  }
  await page.locator('.tab[data-s="완료"]').click();
  await expect(card).toBeVisible();
  await page.locator('.tab[data-s="새 문의"]').click();
  await expect(card).toHaveCount(0);
  await page.locator('.tab[data-s=""]').click();
  await card.locator(".del").click(); await expect(card.locator(".del")).toHaveText("정말 삭제");
  await card.locator(".del").click();
  await expect(page.locator("#toast")).toContainText(`#${ticket} 문의를 지웠어요`);
  await expect(card).toHaveCount(0);
  const no = await ctx.request.post(`${B}/api/inquiry/admin`, { data: { action: "state", id: 999999, state: "완료" }, headers: { origin: B } });
  expect(no.status(), "없는 번호").toBe(404);
  const cross = await ctx.request.post(`${B}/api/inquiry/admin`, { data: { action: "delete", id: 1 }, headers: { origin: "https://evil.example" } });
  expect(cross.status(), "다른 사이트에서 삭제 시도").toBe(403);
  const badState = await ctx.request.post(`${B}/api/inquiry/admin`, { data: { action: "state", id: 1, state: "삭제" }, headers: { origin: B } });
  expect(badState.status()).toBe(400);
  const sx = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
  expect(sx, "가로 밀림").toBe(false);
  await ctx.close();
});

test("관리자: 30건씩 쪽 나눔(058: 100건만 보이던 문제)", async ({ browser, request }, info) => {
  only390(info);
  for (let i = 0; i < 31; i++) await post(request, { kind: "use", body: `[가상] 쪽 ${i}` });
  const ctx = await adminCtx(browser); const page = await ctx.newPage();
  await page.goto(`${B}/inquiry/admin/`);
  await expect(page.locator(".item")).toHaveCount(30);
  await expect(page.locator("#pager")).toContainText("1 /");
  await page.locator('#pager [data-p="2"]').click();
  await expect(page.locator("#pager")).toContainText("2 /");
  await expect(page.locator(".item").first()).toBeVisible();
  await ctx.close();
});

test("보관 기간(151): 처리 여부와 상관없이 접수 180일 뒤 자동 삭제, 그 전엔 남음 + 곧 삭제 표시", async ({ browser, request }, info) => {
  only390(info);
  const DAY = 86400000, ids = {};
  for (const k of ["done181", "done91", "done179", "open181", "open170", "open100"]) ids[k] = (await post(request, { kind: "use", body: `[가상] 보관 ${k}` })).body.ticket;
  const ctx = await adminCtx(browser);
  for (const k of ["done181", "done91", "done179"]) await ctx.request.post(`${B}/api/inquiry/admin`, { data: { action: "state", id: ids[k], state: "완료" }, headers: { origin: B } });
  for (const [k, d] of [["done181", 181], ["done91", 91], ["done179", 179], ["open181", 181], ["open170", 170], ["open100", 100]]) await ctx.request.get(`${B}/__test/age?id=${ids[k]}&ms=${d * DAY}`);
  const all = []; for (let p = 1; p < 10; p++) { const d = await (await ctx.request.get(`${B}/api/inquiry/admin?page=${p}`)).json(); all.push(...d.items.map((x) => x.id)); if (p >= d.pages) break; }
  expect(all.includes(ids.done181), "완료·접수 181일 → 삭제").toBe(false);
  expect(all.includes(ids.open181), "미처리·접수 181일 → 삭제").toBe(false);
  expect(all.includes(ids.done91), "완료·접수 91일 → 남음(옛 '완료 90일' 규칙 없음)").toBe(true);
  expect(all.includes(ids.done179), "완료·접수 179일 → 남음").toBe(true);
  expect(all.includes(ids.open170), "미처리 170일 → 남음").toBe(true);
  // 곧 삭제(30일 안) 모아 보기: 170일 된 미처리는 들어가고(10일 뒤 삭제), 100일 된 건 안 들어감
  const soon = await (await ctx.request.get(`${B}/api/inquiry/admin?soon=1`)).json();
  const s170 = soon.items.find((x) => x.id === ids.open170);
  expect(s170 && s170.delete_in_days, "170일 → 10일 뒤 삭제 예정").toBe(10);
  expect(soon.items.some((x) => x.id === ids.open100)).toBe(false);
  const page = await ctx.newPage(); await page.goto(`${B}/inquiry/admin/`);
  await expect(page.locator("#soonbar")).toContainText("자동 삭제될 미처리 문의");
  await page.locator("#soonbar").click();
  await expect(page.locator(`.item[data-id="${ids.open170}"] .pill.dd`)).toHaveText("10일 뒤 삭제");
  await ctx.close();
});

test("134: 132 이전에 접수된 '회신 이메일 있는' 옛 문의는 지워지지 않고 관리자 접수함에 그대로 보임", async ({ browser, request }, info) => {
  only390(info);
  const id = await (await request.get(`${B}/__test/seed-old`)).text();   // 가상 옛 문의 1건(시험 서버 메모리)
  const ctx = await adminCtx(browser); const page = await ctx.newPage();
  await page.goto(`${B}/inquiry/admin/`);
  const card = page.locator(`.item[data-id="${id}"]`);
  await expect(card, "옛 문의 보존").toBeVisible();
  await expect(card).toContainText("132 이전 옛 문의");
  await expect(card.locator('.meta a[href^="mailto:old-parent@example.com"]'), "옛 회신 이메일 표시 유지(기존 자료 보존)").toHaveCount(1);
  await expect(card.locator(".meta"), "140: 옛 문의는 '회신 주소(예전 문의)'로 표시").toContainText("회신 주소(예전 문의)");
  await ctx.close();
});

// 134 v02: 이용 안내·문의 화면의 개인정보 문구가 서버가 실제 저장하는 항목·기간과 맞는지(피트 134 검수 4번)
test("134 v02·151 개인정보 안내: 저장 항목·접수 180일·하루 보관(IP 변환값)·삭제 시점 표시", async ({ page }, info) => {
  only390(info);
  await page.route(/goatcounter\.com|gc\.zgo\.at|raw\.githubusercontent\.com/, (r) => r.abort());
  await page.goto("/yuseong/#about");   /* 앱 화면은 기본 시험 서버(8790), 문의 화면은 8791 */
  await expect(page.locator("#view")).toContainText("개인정보를 묻지 않아요", { timeout: 10000 });
  const about = await page.locator("#view").innerText();
  for (const w of ["문의 종류", "보낸 구와 화면 이름", "처리 여부와 상관없이 접수 180일", "하루가 지나면 지울 대상", "관리자가 접수함을 열 때", "조금 늦을 수 있어요"]) expect(about, `이용 안내에 '${w}'`).toContain(w);
  expect(about, "옛 문구(글만 보관) 남지 않음").not.toContain("적은 글만 처리를 위해");
  expect(about, "151: 옛 '90일' 문구 없음").not.toContain("90일");
  expect(about, "하루만·하루 동안 단정 표현 없음(피트 134 v02 재검수 4)").not.toMatch(/하루만|하루 동안/);
  await page.goto(`${B}/inquiry/`);
  const note = await page.locator(".note").first().innerText();
  for (const w of ["문의 종류", "보낸 구와 화면", "처리 여부와 상관없이 접수 180일", "접속 주소(IP)", "하루가 지나면 지울 대상", "조금 늦을 수 있어요"]) expect(note, `문의 화면 안내에 '${w}'`).toContain(w);
  expect(note, "하루 동안 단정 표현 없음").not.toMatch(/하루만|하루 동안/);
  expect(note, "151: 옛 '90일' 문구 없음").not.toContain("90일");
});

// 142: 글 속 이메일·+82 국제 형식 휴대전화 거절 + 정상 문의는 거절하지 않음(가상 값)
test("142 서버: 글 속 이메일·+82 휴대전화 거절, 정상 문의 통과", async ({ request }, info) => {
  only390(info);
  for (const b of ["메일 test@example.com 으로", "a.b-c@mail.co.kr", "연락 +82 10-0000-0000", "연락 +821000000000", "연락 +82 (0)10 0000 0000"])
    expect((await post(request, { kind: "use", body: `[가상] ${b}` })).status, `${b} 거절`).toBe(400);
  expect((await post(request, { kind: "use", body: "[가상] 메일 test@example.com 으로" })).body.msg).toContain("이메일 주소는 지워 주세요");
  for (const b of ["학원 번호가 042-000-0000 으로 바뀌었어요", "대표번호 1588-0000", "https://www.example.com 원문 확인했어요", "@아이랑 앱 좋아요", "C++ 코딩 학원 추가해 주세요", "82점 받았어요 010 버튼"])
    expect((await post(request, { kind: "fix", body: `[가상] ${b}` })).status, `${b} 정상 접수`).toBe(200);
});

// 143: 경계 사례(가상 값) — 변형된 전화·이메일 거절 + 긴 숫자(주문번호·버전)는 잘못 거절하지 않음
test("143 서버: 변형 전화·이메일 거절, 긴 숫자·정상 문의 통과", async ({ request }, info) => {
  only390(info);
  for (const b of ["(010)0000-0000", "010–0000–0000", "82-10-0000-0000", "０１０-００００-００００", "test @ example.com", "test(at)example.com", "test＠example.com", "홍길동@학원.한국"])
    expect((await post(request, { kind: "use", body: `[가상] ${b}` })).status, `${b} 거절`).toBe(400);
  for (const b of ["주문번호 20010123456789", "버전 1.010.1234.5678", "사업자등록번호 123-45-67890", "+82 42-000-0000", "학생 82-10명 정도", "https://instagram.com/@academy_daejeon", "학원명 A@B 코딩"])
    expect((await post(request, { kind: "fix", body: `[가상] ${b}` })).status, `${b} 정상 접수`).toBe(200);
});

// 144: 경계 사례 98건(tests/cases/inquiry_boundary_144.json, 가상 값)을 서버 검사 함수에 그대로 넣어 판정 + 긴 글 검사 속도
test("144 규칙: 경계 98건 판정 일치 + 2,000자 글 검사 속도", async ({}, info) => {
  only390(info);
  const { validate } = await import("../../functions/_shared/inquiry.js");
  const c = require("../cases/inquiry_boundary_144.json");
  const strip = (b) => b.replace(/ \([^)]*\)$/, "");
  const kind = (v) => (v.ok ? "" : v.msg.startsWith("전화") ? "전화" : v.msg.startsWith("이메일") ? "메일" : v.msg.startsWith("주민") ? "주민" : "기타");
  for (const [b, k] of c.block) expect(kind(validate({ kind: "use", body: `[가상] ${strip(b)}` })), `${b} → ${k} 거절`).toBe(k);
  for (const b of c.pass) expect(kind(validate({ kind: "fix", body: `[가상] ${b}` })), `${b} 접수`).toBe("");
  for (const b of ["가1".repeat(999), "가".repeat(1999), "a.".repeat(999) + "@", "0".repeat(1999)]) {
    const t = performance.now(); for (let i = 0; i < 5; i++) validate({ kind: "fix", body: b }); const ms = (performance.now() - t) / 5;
    expect(ms, `2,000자 글 검사 ${ms.toFixed(1)}ms (Cloudflare 무료 요청당 계산 10ms 안쪽 목표, 시험 기계 차이 감안 30ms 기준)`).toBeLessThan(30);
  }
});

// 148: 글자 아주 크게(300·350·400%)에서 문의 화면 — 가로 밀림 0, 화면 밖으로 잘리는 글·칸 0, 입력칸 최소 폭
for (const z of [3, 3.5, 4]) {
  test(`148 문의 화면 글자 ${z * 100}%: 가로 밀림·잘림 없음`, async ({ browser }, info) => {
    only390(info);
    const ctx = await browser.newContext({ viewport: { width: Math.round(412 / z), height: Math.round(915 / z) }, deviceScaleFactor: 2.625 * z, isMobile: true, hasTouch: true });
    const page = await ctx.newPage();
    await page.goto(`${B}/inquiry/`);
    await page.locator("input[name=kind][value=use]").check();
    const m = await page.evaluate(() => {
      const vw = document.documentElement.clientWidth;
      const cut = [...document.querySelectorAll("label,button,a,textarea,h1,p,small,b,legend,.hint,.note,.warn,.cnt")]
        .filter((e) => e.offsetParent !== null && e.getBoundingClientRect().width > 0 && e.getBoundingClientRect().right > vw + 1)
        .map((e) => (e.innerText || e.tagName).trim().slice(0, 12));
      const ta = document.querySelector("textarea");
      return { sx: document.documentElement.scrollWidth - vw, cut, ta: Math.round(ta.clientWidth), vw };
    });
    expect(m.sx, `가로 밀림 ${m.sx}px`).toBeLessThanOrEqual(1);
    expect(m.cut, "화면 밖으로 잘리는 글·칸").toEqual([]);
    expect(m.ta, `입력칸 폭 ${m.ta}px (화면 ${m.vw}px)`).toBeGreaterThanOrEqual(m.vw * 0.45);
    await ctx.close();
  });
}

// 150: 관리자 비밀번호 상태 안내 — 비었을 때·12자 미만·12자 이상(가상 값)
test("150 관리자 비밀번호: 빈 값·짧은 값·정상 구분", async ({}, info) => {
  only390(info);
  const { passwordReady, passwordProblemMsg } = await import("../../functions/_shared/inquiry.js");
  expect(passwordReady({ ADMIN_PASSWORD: "" })).toBe(false);
  expect(passwordProblemMsg({ ADMIN_PASSWORD: "" })).toContain("아직 설정되지 않았어요");
  expect(passwordReady({ ADMIN_PASSWORD: "  short1234  " })).toBe(false);
  expect(passwordProblemMsg({ ADMIN_PASSWORD: "short1234" })).toContain("12자 이상");
  expect(passwordReady({ ADMIN_PASSWORD: " gasang12345678 " })).toBe(true);
});

/* 271 홈 가 안(피트 시안 v02 + 알레르기 보완 fbd3395). 모든 학교·급식·아이 정보는 시험 안에서 만든 가상 자료다(실제 자료·운영 변경 없음). */
const { test, expect } = require("@playwright/test");
const NS = "yuseong:", A = "TEST-A", B = "TEST-B";
const ymd = (n = 0) => { const d = new Date(); d.setDate(d.getDate() + n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
const y8 = (n) => ymd(n).replace(/-/g, "");
const LUNCH = [["가상현미밥", ""], ["가상미역국", "5.6"], ["가상달걀말이", "1.5"], ["가상배추김치", "9"], ["가상우유", "2"]];
const meals = (o = {}) => Object.assign({ updated_at: ymd() + " 06:00:00", from: y8(0), to: y8(7), source: "가상 급식 자료", schools: { [A]: [[ymd(), "중식", LUNCH, "700"]], [B]: [[ymd(), "중식", [["가상보리밥", ""], ["가상새우볶음", "9"], ["가상콩나물국", "5"]], "650"]] } }, o);
const school = (code, name, events) => ({ code, name, level: "초등학교", address: "가상 주소", gu: "유성구", dong: "가상동", events });
const latest = () => ({ region: "유성구", updated_at: ymd() + " 06:00:00", period: { from: y8(0), to: y8(60) }, school_count: 2, public_holidays: [], highlights: [], source: "가상 학사 자료",
  schools: [school(A, "가상푸른숲행복미래희망초등학교", [{ date: ymd(), name: "겨울방학전학급별안전교육및생활수칙안내회", holiday: false }]), school(B, "가상별빛초등학교", [{ date: ymd(1), name: "가상 학급 활동", holiday: false }])] });
const hosp = { city: "유성", updated: ymd(), clinics: [{ n: "가상소아과", id: "h1", k: "의원", d: ["소아청소년과"], h: Array(8).fill("00002359") }], hospitals: [], er: [], pharm: [], depts: ["소아청소년과"] };
const kid = (id, code, al, extra = {}) => Object.assign({ id, code, al, pic: 0, color: 0, grade: 2, gy: new Date().getFullYear(), acas: [] }, extra);

async function open(page, { kids = [], m = meals(), mStatus = 200, held = [], path = "/yuseong/" } = {}) {
  const seen = []; page.on("request", (r) => seen.push(r.url() + " " + (r.postData() || "")));
  const files = {}; ["latest.json", "meals.json", "academies.json", "hospitals.json", "benefits.json", "events.json", "weather.json", "kinder.json", "libs.json", "books.json"].forEach((f) => (files[f] = { published: !["benefits.json", "events.json", "weather.json", "kinder.json", "libs.json", "books.json", ...held].includes(f), updated: ymd() }));
  const js = (o, status = 200) => (r) => r.fulfill({ status, contentType: "application/json", body: JSON.stringify(o) });
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  await page.route(/_status\.json/, js({ files })); await page.route(/latest\.json/, js(latest())); await page.route(/hospitals\.json/, js(hosp));
  await page.route(/meals\.json/, mStatus === 200 ? js(m) : (r) => r.fulfill({ status: mStatus, body: "" }));
  await page.addInitScript(([k, v]) => { if (!sessionStorage.getItem("seed")) { sessionStorage.setItem("seed", "1"); localStorage.clear(); if (v.length) localStorage.setItem(k, JSON.stringify(v)); } }, [NS + "edu.kids", kids]);
  await page.goto(path); await page.waitForSelector("#h-today"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
  return seen;
}
const box = (page, sel) => page.locator(sel).first().boundingBox();
const navTop = async (page) => (await box(page, "nav.nav")).y;
const row = (page, name) => page.locator(".t-row", { has: page.locator("b", { hasText: name }) }).locator("span");

test("271 첫 방문: 검색·메뉴 6칸이 하단 탭 위 첫 화면에 보임", async ({ page }) => {
  await open(page);
  const nav = await navTop(page), s = await box(page, ".search-v2"), m = await box(page, ".m6");
  expect(s.y).toBeLessThan(260); expect(m.y + m.height, "메뉴 끝이 탭보다 위").toBeLessThanOrEqual(nav);
  await expect(page.locator(".m6 button")).toHaveCount(6); await expect(page.locator(".m6 .bi svg")).toHaveCount(6);
  await expect(page.locator(".m6 .soon")).toHaveCount(2);
  await expect(row(page, "학교 일정")).toHaveText("오늘 1건 · 내일 1건"); await expect(row(page, "오늘 급식")).toHaveText("학교를 고르면 보여요");
  await expect(page.locator(".h-alert,.t-warn")).toHaveCount(0);
});
test("271 작은 화면 360×740: 메뉴가 가려지지 않고, 알레르기 경고가 첫 화면에 보임", async ({ page }, info) => {
  test.skip(info.project.name !== "폰360", "한 번만"); await page.setViewportSize({ width: 360, height: 740 });
  await open(page); let m = await box(page, ".m6"); expect(m.y + m.height).toBeLessThanOrEqual(await navTop(page));
  await page.evaluate(([k, v]) => localStorage.setItem(k, JSON.stringify(v)), [NS + "edu.kids", [kid("a", A, [1])]]); await page.reload(); await page.waitForSelector(".h-alert");
  const a = await box(page, ".h-alert"); expect(a.y + a.height).toBeLessThanOrEqual(await navTop(page));
});
test("271 경고: 해당 음식 전부·알레르기 이름, 급식 줄 바로 아래에도, 생략 없음", async ({ page }) => {
  await open(page, { kids: [kid("a", A, [1, 2, 5])] });
  await expect(row(page, "오늘 급식")).toHaveText("가상현미밥 · 가상미역국 외");
  const want = "⚠️ 난류·우유·대두 표시 메뉴: 가상미역국, 가상달걀말이, 가상우유";
  await expect(page.locator(".t-warn")).toHaveText(want); await expect(page.locator(".h-alert p")).toHaveText(want);
  expect(await page.evaluate(() => document.querySelector(".t-warn").previousElementSibling.textContent)).toContain("오늘 급식");
  const a = await box(page, ".h-alert"); expect(a.y + a.height).toBeLessThanOrEqual(await navTop(page));
  for (const s of [".t-warn", ".h-alert p"]) expect(await page.locator(s).evaluate((e) => e.scrollWidth <= e.clientWidth && parseFloat(getComputedStyle(e).fontSize) >= 17 && getComputedStyle(e).textOverflow !== "ellipsis")).toBe(true);
  await expect(page.locator("#h-today .t-note")).toContainText("표시가 없어도 안전하다는 뜻은 아니에요");
});
test("271 아이 둘: 섞이지 않고, 고르지 않은 아이 경고도 위에 남음", async ({ page }) => {
  await open(page, { kids: [kid("a", A, [1]), kid("b", B, [9], { pic: 1, color: 1 })] });
  await expect(page.locator(".h-alert p")).toHaveCount(2);
  await expect(page.locator(".t-warn")).toHaveText("⚠️ 난류 표시 메뉴: 가상달걀말이");
  await page.locator(".t-kids button").nth(1).click();
  await expect(page.locator(".t-warn")).toHaveText("⚠️ 새우 표시 메뉴: 가상새우볶음"); await expect(row(page, "오늘 급식")).toHaveText("가상보리밥 · 가상새우볶음 외");
  await expect(page.locator(".h-alert p").nth(0)).toContainText("가상달걀말이"); await expect(page.locator(".h-alert p").nth(1)).toContainText("가상새우볶음"); await expect(page.locator(".h-alert p").nth(1)).not.toContainText("달걀");
  await page.locator(".t-row", { hasText: "오늘 급식" }).click(); await expect(page).toHaveURL(new RegExp(`#school/${B}$`));
});
test("271 조식·석식의 알레르기 음식도 표시", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  await open(page, { kids: [kid("a", A, [1])], m: meals({ schools: { [A]: [[ymd(), "중식", [["가상밥", ""]], ""], [ymd(), "석식", [["가상오믈렛", "1"]], ""]] } }) });
  await expect(page.locator(".t-warn")).toHaveText("⚠️ 난류 표시 메뉴: 가상오믈렛(석식)");
});
for (const [name, o] of [
  ["서버 오류", { mStatus: 500 }], ["학교가 자료에서 빠짐", { m: meals({ schools: {} }) }], ["3일 전 자료", { m: meals({ updated_at: ymd(-3) + " 06:00:00" }) }],
  ["기간 밖", { m: meals({ from: y8(-9), to: y8(-1) }) }], ["음식 목록이 빔", { m: meals({ schools: { [A]: [[ymd(), "중식", [], ""]] } }) }], ["갱신일 없음", { m: meals({ updated_at: "" }) }]])
  test(`271 확인 불가: ${name} → '없음'으로 보이지 않음`, async ({ page }, info) => {
    test.skip(info.project.name !== "폰390", "한 번만");
    await open(page, { kids: [kid("a", A, [1])], ...o });
    await expect(row(page, "오늘 급식")).toHaveText("급식·알레르기 확인 불가"); await expect(page.locator(".h-alert")).toContainText("급식·알레르기 확인 불가");
    await expect(page.locator("#h-today")).not.toContainText("급식 없음"); await expect(page.locator(".t-warn")).toHaveCount(0);
  });
test("271 오늘만 급식이 없는 날은 '없음'", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  await open(page, { kids: [kid("a", A, [1])], m: meals({ schools: { [A]: [[ymd(1), "중식", LUNCH, ""]] } }) });
  await expect(row(page, "오늘 급식")).toHaveText("오늘 등록된 급식 없음"); await expect(page.locator(".h-alert,.t-warn")).toHaveCount(0);
});
test("271 잠금: 잠그면 아이·학교·알레르기·학원이 바로 사라지고, 풀면 다시 보임", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만"); test.setTimeout(90000);
  await open(page, { kids: [kid("a", A, [1], { acas: [] })] });
  await expect(page.locator(".h-alert")).toBeVisible();
  expect(await page.evaluate(() => lockSet("2580"))).toBe(true);
  await page.evaluate(() => { lockAuto("hidden"); });
  await expect(page.locator(".t-lock")).toContainText("우리 아이 정보 잠김"); await expect(page.locator(".h-alert,.t-warn,.t-kids")).toHaveCount(0);
  const html = await page.locator("#view").innerHTML(); for (const w of ["가상푸른숲", "난류", "달걀말이", "겨울방학전", A]) expect(html, w).not.toContain(w);
  await page.locator(".t-lock button").click(); await expect(page.locator("#lpBody")).toContainText("잠금 번호");
  expect(await page.evaluate(() => lockTry("2580"))).toBe(true); await page.evaluate(() => { closeSheet(); render(); });
  await expect(page.locator(".t-warn")).toContainText("가상달걀말이");
});
test("271 유출: 알레르기·경고·아이 학교가 어떤 요청에도 실리지 않음", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  const seen = await open(page, { kids: [kid("a", A, [1, 9])] }); await page.locator(".t-row", { hasText: "소아과" }).click(); await page.waitForTimeout(500);
  const all = decodeURIComponent(seen.join("\n")); for (const w of ["난류", "새우", "달걀말이", A, "edu.kids"]) expect(all, w).not.toContain(w);
});
test("271 급식 보류 상태: 메뉴를 보이지 않음", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  await open(page, { kids: [kid("a", A, [1])], held: ["meals.json"] }); await expect(row(page, "오늘 급식")).toHaveText("공식 자료 확인 중 · 준비 중");
});
test("271 소아과 줄: 예정 시간·전화 확인, 누르면 병원 화면", async ({ page }) => {
  await open(page); await expect(page.locator("#t-hosp")).toHaveText("진료 예정 시간 안 1곳 · 전화 확인"); await expect(page.locator("body")).not.toContainText("지금 진료 중");
  await page.locator("#t-hosp").click(); await expect(page).toHaveURL(/#hosp$/); expect(await page.evaluate(() => document.body.classList.contains("h271on"))).toBe(false);
});
test("271 글자 확대 흉내(195·130폭)·PC: 옆 넘침 0, 누르는 곳 44px, 글자 16px 이상, 탭이 가리지 않음", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만"); test.setTimeout(120000);
  await open(page, { kids: [kid("a", A, [1, 2, 5, 9]), kid("b", B, [9], { pic: 1, color: 1 })] });
  for (const [w, h] of [[390, 800], [360, 740], [320, 640], [260, 533], [195, 400], [130, 267], [768, 1024], [1280, 800]]) {
    await page.setViewportSize({ width: w, height: h }); await page.waitForTimeout(150);
    const r = await page.evaluate(() => {
      const vis = (e) => e.getClientRects().length && getComputedStyle(e).visibility !== "hidden", R = (e) => e.getBoundingClientRect();
      const small = [...document.querySelectorAll("#view button,#view a,#view input,.navi")].filter((e) => vis(e) && (R(e).height < 43.5 || R(e).width < 43.5)).map((e) => (e.textContent.trim() || e.ariaLabel) + Math.round(R(e).width) + "x" + Math.round(R(e).height));
      const tiny = [...document.querySelectorAll("#view *,.navi")].filter((e) => e.tagName !== "SUP" && vis(e) && [...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim()) && parseFloat(getComputedStyle(e).fontSize) < 16).map((e) => e.textContent.trim().slice(0, 20));
      scrollTo(0, 1e7); const last = R(document.querySelector(".h-src")).bottom, nav = document.querySelector("nav.nav"), cover = getComputedStyle(nav).position === "fixed" ? last - R(nav).top : 0; scrollTo(0, 0);
      return { over: document.documentElement.scrollWidth - innerWidth, small, tiny, cover };
    });
    expect(r.over, `${w} 넘침`).toBeLessThanOrEqual(0); expect(r.small, `${w} 작은 단추`).toEqual([]); expect(r.tiny, `${w} 작은 글자`).toEqual([]); expect(r.cover, `${w} 탭 가림`).toBeLessThanOrEqual(0);
  }
});

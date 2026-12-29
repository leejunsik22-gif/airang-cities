// 309: '가족에게 보내기' 단추 — 입구·구별 홈. 보내는 것은 효숲 주소와 소개 글뿐(아이·학교 정보 없음), 보내기 창 없음·취소·복사 실패 처리, 큰 글자 넘침 없음
const { test, expect } = require("@playwright/test");
test.use({ serviceWorkers: "block" });
const KID = "열매반-가상학교-알레르기5";   // 가상 아이 정보(이 글자가 보내는 글에 섞이면 실패)
async function stub(page, mode) {   // mode: share | abort | noshare | noclip
  await page.route(/goatcounter|gc\.zgo\.at|raw\.githubusercontent|fonts\.(googleapis|gstatic)/, (r) => r.abort());
  await page.addInitScript(([mode, KID]) => {
    window.__sent = []; window.__copied = [];
    try { localStorage.setItem("yuseong:edu.kids", JSON.stringify([{ id: "k1", pic: 0, color: 0, school: KID, grade: 3, al: [5] }])); localStorage.setItem("yuseong:edu.installDone", "1"); } catch (e) {}
    const nav = window.navigator;
    if (mode === "share") Object.defineProperty(nav, "share", { configurable: true, value: (d) => { window.__sent.push(d); return Promise.resolve(); } });
    else if (mode === "abort") Object.defineProperty(nav, "share", { configurable: true, value: (d) => { window.__sent.push(d); const e = new Error("취소"); e.name = "AbortError"; return Promise.reject(e); } });
    else Object.defineProperty(nav, "share", { configurable: true, value: undefined });
    Object.defineProperty(nav, "clipboard", { configurable: true, value: mode === "noclip" ? { writeText: () => Promise.reject(new Error("막힘")) } : { writeText: (t) => { window.__copied.push(t); return Promise.resolve(); } } });
  }, [mode, KID]);
}
const clean = (s) => { expect(s).not.toContain(KID); expect(s).not.toMatch(/[?#]/); };

test.describe("309 가족에게 보내기", () => {
  test.beforeEach(({}, info) => test.skip(info.project.name !== "폰390", "한 번만"));

  test("입구: 위치 안내 아래 단추, 보내기 창에 효숲 주소·소개 글만", async ({ page }) => {
    await stub(page, "share"); await page.goto("/entry/?kid=1#x");
    const b = page.locator("#btn-share"); await expect(b).toBeVisible();
    await expect(b).toContainText("가족에게 보내기"); await expect(b).toContainText("카카오톡이나 문자 등으로 효숲 주소를 보내요");
    const below = await page.evaluate(() => document.querySelector(".note").getBoundingClientRect().bottom <= document.querySelector("#btn-share").getBoundingClientRect().top);
    expect(below).toBe(true);
    await b.click();
    const s = await page.evaluate(() => window.__sent);
    expect(s.length).toBe(1);
    expect(s[0].url).toBe("https://hyoforest.com/");
    expect(s[0].text).toBe("대전 5개 구 학교 일정·급식·학원·병원을 한곳에서 보는 무료 서비스예요. 가입 없이 바로 써요.");
    clean(JSON.stringify(s[0]).replace(s[0].url, ""));
    await expect(page.locator("#share-msg")).toBeHidden();
  });
  test("입구: 보내기 창 없음 → 소개 글+주소 복사 안내", async ({ page }) => {
    await stub(page, "noshare"); await page.goto("/entry/"); await page.locator("#btn-share").click();
    await expect(page.locator("#share-msg")).toHaveText("주소를 복사했어요. 카카오톡에 붙여 넣어 보내 주세요.");
    const c = await page.evaluate(() => window.__copied); expect(c.length).toBe(1); expect(c[0]).toContain("https://hyoforest.com/"); expect(c[0]).not.toContain(KID);
  });
  test("입구: 취소하면 아무 안내도 복사도 없음", async ({ page }) => {
    await stub(page, "abort"); await page.goto("/entry/"); await page.locator("#btn-share").click(); await page.waitForTimeout(300);
    await expect(page.locator("#share-msg")).toBeHidden(); expect(await page.evaluate(() => window.__copied.length)).toBe(0);
  });
  test("입구: 복사도 안 되면 주소를 글로 보여 줌", async ({ page }) => {
    await stub(page, "noclip"); await page.goto("/entry/"); await page.locator("#btn-share").click();
    await expect(page.locator("#share-msg")).toHaveText("주소는 hyoforest.com 이에요.");
  });

  test("구 홈(아이 등록 상태): '저장한 곳' 앞 큰 단추, 보내는 주소에 아이 정보·?#가 붙지 않음", async ({ page }) => {
    await stub(page, "share"); await page.goto("/yuseong/?school=x#home");
    const card = page.locator("#view button.kidadd", { hasText: "가족에게 보내기" });
    await expect(card).toBeVisible({ timeout: 15000 });
    await expect(card).toContainText("효숲 주소만 가요. 우리 아이 정보는 함께 가지 않아요");
    await card.click();
    const s = await page.evaluate(() => window.__sent);
    expect(s.length).toBe(1);
    expect(new URL(s[0].url).pathname).toBe("/yuseong/");
    clean(s[0].url); expect(JSON.stringify(s[0])).not.toContain(KID);
  });
  test("구 홈: 위쪽 작은 보내기 그림 단추는 그대로", async ({ page }) => {
    await stub(page, "share"); await page.goto("/yuseong/#home");
    await expect(page.locator("#view button.kidadd", { hasText: "가족에게 보내기" })).toBeVisible({ timeout: 15000 });
    expect(await page.locator('[onclick*="shareApp"]').count()).toBeGreaterThanOrEqual(2);
  });
});

for (const [w, z] of [[360, 1], [412, 1], [412, 2], [412, 3]]) test(`309 넘침 없음 — 너비 ${w}, 글자 ${z * 100}%`, async ({ browser }, info) => {
  test.skip(info.project.name !== "폰390", "폭을 직접 정하는 시험 — 폰390에서 한 번만");
  const ctx = await browser.newContext({ baseURL: info.project.use.baseURL, viewport: { width: Math.round(w / z), height: Math.round(915 / z) }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, locale: "ko-KR", serviceWorkers: "block" });
  await ctx.route(/goatcounter|gc\.zgo\.at|raw\.githubusercontent|fonts\.(googleapis|gstatic)/, (r) => r.abort());
  const p = await ctx.newPage();
  for (const [u, sel] of [["/entry/", "#btn-share"], ["/djseogu/#home", "#view button.kidadd >> text=가족에게 보내기"]]) {
    await p.goto(u); await expect(p.locator(sel).first()).toBeVisible({ timeout: 15000 });
    const r = await p.evaluate((sel) => { const vw = document.documentElement.clientWidth; const el = sel.startsWith("#btn") ? document.querySelector(sel) : [...document.querySelectorAll("#view button.kidadd")].find(b => b.textContent.includes("가족에게 보내기")); const b = el.getBoundingClientRect(); const kids = [...el.querySelectorAll("b,small")].map(x => x.getBoundingClientRect()); return { vw, sw: document.documentElement.scrollWidth, l: b.left, r: b.right, kr: Math.max(...kids.map(k => k.right)) }; }, sel);
    expect(r.sw, `${u}: 가로 넘침 없음`).toBeLessThanOrEqual(r.vw + 1);
    expect(r.r, `${u}: 단추가 화면 안`).toBeLessThanOrEqual(r.vw + 1);
    expect(r.kr, `${u}: 글자가 단추 안`).toBeLessThanOrEqual(r.r + 1);
  }
  await ctx.close();
});

test.describe("309 v02 피트 보완", () => {
  test.beforeEach(({}, info) => test.skip(info.project.name !== "폰390", "한 번만"));
  test("구 홈: 보내기 창 오류(취소 아님)면 복사 안내로 이어짐", async ({ page }) => {
    await page.route(/goatcounter|gc\.zgo\.at|raw\.githubusercontent|fonts\.(googleapis|gstatic)/, (r) => r.abort());
    await page.addInitScript(() => { window.__copied = []; Object.defineProperty(navigator, "share", { configurable: true, value: () => { const e = new Error("x"); e.name = "NotAllowedError"; return Promise.reject(e); } }); Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: (t) => { window.__copied.push(t); return Promise.resolve(); } } }); });
    await page.goto("/yuseong/#home");
    await page.locator("#view button.kidadd", { hasText: "가족에게 보내기" }).click({ timeout: 15000 });
    await expect.poll(() => page.evaluate(() => window.__copied.length)).toBe(1);
    expect(await page.evaluate(() => window.__copied[0])).not.toMatch(/[?#]/);
  });
  test("구 홈: 취소하면 복사·안내 없음", async ({ page }) => {
    await page.route(/goatcounter|gc\.zgo\.at|raw\.githubusercontent|fonts\.(googleapis|gstatic)/, (r) => r.abort());
    await page.addInitScript(() => { window.__copied = []; Object.defineProperty(navigator, "share", { configurable: true, value: () => { const e = new Error("x"); e.name = "AbortError"; return Promise.reject(e); } }); Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: (t) => { window.__copied.push(t); return Promise.resolve(); } } }); });
    await page.goto("/yuseong/#home");
    await page.locator("#view button.kidadd", { hasText: "가족에게 보내기" }).click({ timeout: 15000 });
    await page.waitForTimeout(400); expect(await page.evaluate(() => window.__copied.length)).toBe(0);
  });
  test("입구: 복사 안내 뒤 다시 눌러 취소하면 지난 안내가 사라짐", async ({ page }) => {
    await page.route(/goatcounter|gc\.zgo\.at|raw\.githubusercontent|fonts\.(googleapis|gstatic)/, (r) => r.abort());
    await page.addInitScript(() => { window.__n = 0; Object.defineProperty(navigator, "share", { configurable: true, value: () => { window.__n++; const e = new Error("x"); e.name = window.__n === 1 ? "NotAllowedError" : "AbortError"; return Promise.reject(e); } }); Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: () => Promise.resolve() } }); });
    await page.goto("/entry/"); const b = page.locator("#btn-share");
    await b.click(); await expect(page.locator("#share-msg")).toHaveText("주소를 복사했어요. 카카오톡에 붙여 넣어 보내 주세요.");
    await b.click(); await expect(page.locator("#share-msg")).toBeHidden();
  });
});

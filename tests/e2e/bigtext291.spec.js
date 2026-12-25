// 291: 인기 도서·소식 큰 글자 회귀시험 — 가로 넘침 0, 아래 메뉴 5칸 화면 안, 책 제목 칸이 화면 폭 60% 이상(0px 로 줄지 않음), 소식 버전 표시 안 잘림
const { test, expect } = require("@playwright/test");
for (const z of [2, 2.5, 3]) test(`291 인기 도서·소식 글자 ${Math.round(z * 100)}%`, async ({ browser }, info) => {
  test.skip(info.project.name !== "폰390", "폭을 직접 정하는 시험 — 폰390에서 한 번만");
  const ctx = await browser.newContext({ baseURL: info.project.use.baseURL, viewport: { width: Math.round(412 / z), height: Math.round(915 / z) }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, locale: "ko-KR" });
  await ctx.route(/goatcounter|gc\.zgo\.at|raw\.githubusercontent|aladin|pstatic/, (r) => r.abort());
  const p = await ctx.newPage();
  for (const h of ["books", "news"]) {
    await p.goto(`/yuseong/#${h}`); await p.waitForTimeout(2500);
    await expect(p.locator(h === "books" ? "#view .book" : "#view .news-head").first()).toBeVisible({ timeout: 8000 });
    const r = await p.evaluate((h) => {
      const vw = document.documentElement.clientWidth, sw = document.documentElement.scrollWidth;
      const navOut = [...document.querySelectorAll(".nav .navi")].filter(n => n.getBoundingClientRect().right > vw + 1).length;
      const tt = h === "books" ? Math.min(...[...document.querySelectorAll("#view .book .tt")].slice(0, 10).map(e => e.getBoundingClientRect().width)) : vw;
      const ver = h === "news" ? [...document.querySelectorAll("#view .news-head > span")].slice(0, 10).filter(s => s.getBoundingClientRect().right > vw).length : 0;
      return { vw, sw, navOut, tt, ver };
    }, h);
    expect(r.sw, `${h}: 가로 넘침 없음`).toBeLessThanOrEqual(r.vw + 1);
    expect(r.navOut, `${h}: 아래 메뉴 5칸 모두 화면 안`).toBe(0);
    expect(r.tt, `${h}: 책 제목 칸이 화면 폭 60% 이상`).toBeGreaterThanOrEqual(r.vw * 0.6);
    expect(r.ver, `${h}: 소식 버전 표시 안 잘림`).toBe(0);
    if (z === 3) await test.info().attach(`${h}-300%`, { body: await p.screenshot(), contentType: "image/png" });
  }
  await ctx.close();
});

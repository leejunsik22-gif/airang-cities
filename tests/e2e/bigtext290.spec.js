// 290: 대표 갤럭시 글자 최대 영상(2026-12-25) — 동네병원·혜택 화면 큰 글자 회귀시험
// ① 가로 넘침 없음(아래 메뉴 5칸 모두 화면 안) ② 저장(별) 아이콘 보임 ③ 진료 시각이 숫자 중간에서 안 끊김 ④ 꼬리표 한 줄 3글자 이상 ⑤ 병원 종류 단추 글자 안 겹침
const { test, expect } = require("@playwright/test");
for (const z of [2, 2.5, 3]) test(`290 동네병원·혜택 글자 ${Math.round(z * 100)}%`, async ({ browser }, info) => {
  test.skip(info.project.name !== "폰390", "폭을 직접 정하는 시험 — 폰390에서 한 번만");
  const ctx = await browser.newContext({ baseURL: info.project.use.baseURL, viewport: { width: Math.round(412 / z), height: Math.round(915 / z) }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, locale: "ko-KR" });
  await ctx.route(/goatcounter|gc\.zgo\.at|raw\.githubusercontent|aladin/, (r) => r.abort());
  const p = await ctx.newPage();
  for (const h of ["hosp", "bene"]) {
    await p.goto(`/yuseong/#${h}`); await p.waitForTimeout(2500);
    const head = h === "hosp" ? ".hs-head" : ".bene-head";
    await expect(p.locator(`#view ${head}`).first()).toBeVisible({ timeout: 8000 });
    const r = await p.evaluate((head) => {
      const vw = document.documentElement.clientWidth, sw = document.documentElement.scrollWidth;
      const navOut = [...document.querySelectorAll(".nav .navi")].filter(n => n.getBoundingClientRect().right > vw + 1).length;
      const star = document.querySelector(`#view ${head} .fav-btn svg`).getBoundingClientRect();
      const times = [...document.querySelectorAll("#view .hs-sub span")].filter(s => /^\d{1,2}:\d{2}$/.test(s.textContent)).slice(0, 20);
      const brokenTimes = times.filter(s => s.getClientRects().length > 1).length;
      const tags = [...document.querySelectorAll(`#view ${head} span[style*="border-radius:8px"]`)].slice(0, 20);
      const thin = tags.filter(t => { const f = parseFloat(getComputedStyle(t).fontSize); return t.textContent.length >= 3 && t.getBoundingClientRect().width < f * 2.5; }).map(t => t.textContent);
      const tabs = [...document.querySelectorAll(".hs-tabs > .btn")].filter(b => b.scrollWidth > b.clientWidth + 2).length;
      return { vw, sw, navOut, star: [star.width, star.height], times: times.length, brokenTimes, thin, tabs };
    }, head);
    expect(r.sw, `${h}: 가로 넘침 없음`).toBeLessThanOrEqual(r.vw + 1);
    expect(r.navOut, `${h}: 아래 메뉴 5칸 모두 화면 안`).toBe(0);
    expect(r.star[0], `${h}: 저장 별 아이콘 보임`).toBeGreaterThan(8);
    expect(r.thin, `${h}: 꼬리표가 한 글자씩 세로로 쌓이지 않음`).toEqual([]);
    if (h === "hosp") { expect(r.times, "진료 시각 표시 있음").toBeGreaterThan(0); expect(r.brokenTimes, "진료 시각이 숫자 중간에서 안 끊김").toBe(0); expect(r.tabs, "병원 종류 단추 글자 넘침 없음").toBe(0); }
    if (z === 3) await test.info().attach(`${h}-300%`, { body: await p.screenshot({ fullPage: false }), contentType: "image/png" });
  }
  await ctx.close();
});

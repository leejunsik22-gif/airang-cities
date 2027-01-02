// 325(피트 01-02 ② 318 안전장치): 수집이 막혀 직전 날씨 파일이 남아도 '오늘 날씨'로 잘못 보이지 않는지 — 시계를 고정(한국 10:00)하고 파일 날짜·발표 시각만 바꿔 실제 화면(homeToday·오늘 한눈에)을 본다. 외부 접속 없음.
const { test, expect } = require("@playwright/test");
test.use({ serviceWorkers: "block" });
const K = new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);          /* 한국 날짜 오늘 */
const Y = new Date(Date.now() + 9 * 3600e3 - 86400e3).toISOString().slice(0, 10); /* 어제 */
const NOW = new Date(`${K}T10:00:00+09:00`);
const CASES = [
  ["정상: 오늘 날짜 · 1시간 전 발표", { date: K, base: `${K} 09:00` }, "show", false],
  ["6시간 넘음: 오늘 날짜 · 7시간 전 발표 → 보이되 '갱신 지연'", { date: K, base: `${K} 03:00` }, "show", true],
  ["12시간 넘음: 오늘 날짜 · 13시간 전(어제 21시) 발표 → 숨김", { date: K, base: `${Y} 21:00` }, "hide"],
  ["수집 실패로 남은 어제 파일: 어제 날짜 · 어제 23시 발표 → 숨김", { date: Y, base: `${Y} 23:00` }, "hide"],
  ["발표 시각 없음 → 숨김", { date: K }, "hide"],
  ["발표 시각이 미래(3시간 뒤) → 숨김", { date: K, base: `${K} 13:00` }, "hide"],
];
for (const [name, f, want, late] of CASES) {
  test(`325 ${name}`, async ({ page }) => {
    await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
    await page.clock.setFixedTime(NOW);
    await page.route(/_status\.json/, async r => { const res = await r.fetch(); let j = {}; try { j = await res.json(); } catch (e) {} j.files = j.files || {}; j.files["weather.json"] = { label: "날씨·미세먼지", published: true, auto_check: "통과", official_verify: "확인 완료" }; await r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(j) }); });
    await page.goto("/yuseong/#home"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(600);
    const r = await page.evaluate((f) => {
      WEATHER = { city: "유성", now: { lo: -7, hi: -3, sky: "눈", icon: "❄️", pop: 60 }, air: { pm10: "좋음", pm25: "좋음" }, ...f }; render();
      const box = document.getElementById("today282"); const d = document.createElement("div"); d.innerHTML = homeToday([]);
      return { ok: wxIsToday(WEATHER), today282: !!box && /최저 -7°/.test(box.innerText), homeToday: /최저 -7°/.test(d.innerText), late: /갱신 지연/.test(box ? box.innerText : "") };
    }, f);
    if (want === "show") { expect(r.ok).toBe(true); expect(r.today282).toBe(true); expect(r.homeToday).toBe(true); expect(r.late).toBe(!!late); }
    else { expect(r.ok).toBe(false); expect(r.today282).toBe(false); expect(r.homeToday).toBe(false); }
  });
}
test("325 눈 오는 날: '눈 60%'·눈 안내(우산 안내 아님)", async ({ page }) => {
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  await page.clock.setFixedTime(NOW);
  await page.goto("/yuseong/#home"); await page.waitForLoadState("networkidle");
  const t = await page.evaluate((K) => { WEATHER = { date: K, base: `${K} 09:00`, now: { lo: -7, hi: -3, sky: "눈", icon: "❄️", pop: 60 } }; const d = document.createElement("div"); d.innerHTML = wxBlock(WEATHER.now); return d.innerText; }, K);
  expect(t).toContain("최고 -3° · 최저 -7° · 눈 60%"); expect(t).toContain("눈 소식"); expect(t).not.toContain("우산");
});

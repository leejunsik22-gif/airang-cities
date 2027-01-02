// 277 날씨: 가상 자료로 홈 날씨 칸에 최고·최저·비 확률과 '기상청 예보 · HH:MM 발표'가 보이는지(외부 접속 없음)
const ST287 = JSON.parse(require("fs").readFileSync(require("path").join(__dirname, "..", "..", "data", "yuseong", "_status.json"), "utf8")).files;   /* 287 v2: 검문은 허용 목록 — 실제 공개 상태를 바탕에 깔고 시험할 자료만 바꿈 */
const { test, expect } = require("@playwright/test");
const kstAgo = (h) => new Date(Date.now() + 9 * 3600e3 - h * 3600e3).toISOString().replace("T", " ").slice(0, 16);   /* 325: 발표 시각은 지금 기준 몇 시간 전(한국 시각) — 12시간 넘으면 앱이 숨김 */
test.use({ serviceWorkers: "block" });
test("277·315 날씨(보류 풂, 아이 없어도 보임): 최고·최저·비 확률과 기상청 예보 발표 시각 표시", async ({ page }) => {
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  const n = new Date(), d = `${n.getFullYear()}-${String(n.getMonth() + 1).padStart(2, "0")}-${String(n.getDate()).padStart(2, "0")}`;   // 앱 todayYmd 와 같은 계산(같은 기기 시간대) — 어제 날짜면 앱이 날씨를 숨긴다
  const WX = { city: "유성", date: d, updated: kstAgo(0.5), now: { sky: "흐림", icon: "☁️", lo: 2, hi: 8, pop: 30 }, base: kstAgo(1), fallback: false, air: { pm10: "보통", pm25: "보통" } };
  await page.route(/_status\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ files: { ...ST287, "weather.json": { published: true } } }) }));
  await page.route(/weather\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(WX) }));
  await page.goto("/yuseong/?t=wx277"); await page.waitForLoadState("networkidle");
  const v = page.locator("#view");
  await expect(v).toContainText("최고 8° · 최저 2° · 비 30%");
  await expect(v).toContainText(`기상청 예보 · ${WX.base.slice(11, 16)} 발표`);
  await expect(v).not.toContainText("갱신 지연");
  await expect(v).toContainText("흐림");
  await expect(v).not.toContainText("미세먼지");   // 277: 피트 조건 — 미세먼지 표시·안내 숨김
  await expect(v).not.toContainText("초미세");
});
test("315 되돌리기: HOLD_FILES 에 날씨를 다시 넣으면 상태 파일이 공개여도 날씨 칸이 닫힘", async ({ page }) => {
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  const n = new Date(), d = `${n.getFullYear()}-${String(n.getMonth() + 1).padStart(2, "0")}-${String(n.getDate()).padStart(2, "0")}`;
  await page.route(/_status\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ files: { ...ST287, "weather.json": { published: true } } }) }));
  await page.route(/weather\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ city: "유성", date: d, now: { sky: "흐림", icon: "☁️", lo: -6, hi: 5, pop: 30 }, base: kstAgo(1) }) }));
  await page.goto("/yuseong/?t=wx277rb"); await page.waitForLoadState("networkidle");
  await expect(page.locator("#view")).toContainText("최저 -6°");   /* 315: 지금은 열림 */
  await page.evaluate(() => { HOLD_FILES["weather.json"] = { published: false, reason: "운영 대조 중", official_verify: "부분 확인" }; render(); });   /* 되돌리기 줄 복원과 같은 상태 */
  await expect(page.locator("#view")).not.toContainText("최저 -6°");
});

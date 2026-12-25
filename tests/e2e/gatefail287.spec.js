// 287 검문 상태(_status.json)를 못 읽어도 보류 메뉴가 열리지 않음(실패 시 닫힘) — 가상, 외부 접속 없음
const { test, expect } = require("@playwright/test");
const fs = require("fs"), path = require("path");
test.use({ serviceWorkers: "block" });
async function block(page) {
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  let n = 0; await page.route(/_status\.json(\?.*)?$/, (r) => { n++; return r.fulfill({ status: 503, body: "down" }); });
  return () => n;
}
test("287 원본 503 → 한 번 더 시도 → 배포 사본으로 판단: 사본에서 보류인 메뉴는 닫힘, 공개인 메뉴는 열림", async ({ page }) => {
  const cnt = await block(page);
  await page.goto("/yuseong/?t=g287a"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(2000);
  expect(cnt(), "원본 두 번 시도").toBeGreaterThanOrEqual(2);
  const src = await page.evaluate(() => GATE_SRC);
  const snap = JSON.parse(fs.readFileSync(path.join(__dirname, "../../data/yuseong/_status.json"), "utf8"));
  expect(src).toBe("snapshot");
  const held = Object.entries(snap.files).filter(([, v]) => v.published === false).map(([k]) => k);
  const r = await page.evaluate((held) => held.map(f => [f, !!(GATE[f] && GATE[f].published === false)]), held);
  for (const [f, closed] of r) expect(closed, f + " 닫혀 있어야").toBe(true);
  expect(await page.evaluate(() => gated("weather") !== null), "날씨는 닫힘").toBe(true);
});
test("287 사본도 없으면(가상) 보류 자료 모두 닫음 — '오늘 운영'처럼 열린 척하지 않음", async ({ page }) => {
  await block(page);
  await page.addInitScript(() => { Object.defineProperty(window, "__noSnap", { value: 1 }); });
  await page.goto("/yuseong/?t=g287b"); await page.waitForLoadState("networkidle");
  const all = await page.evaluate(() => { const o = gateFailClosed(); return Object.values(GATE_FILE).every(f => o[f] && o[f].published === false); });
  expect(all).toBe(true);
});

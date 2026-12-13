/* 205: 급식·병원 동시 오픈(대표 승인 12-12, HYO-022) — 알레르기 번호만 휴대폰 저장 · 백업·불러오기 · 식단/병원/응급실 안내 문구
   - 알레르기 값·겹침 여부가 어떤 요청(같은 서버 포함)에도 실리지 않는지(가상 값)
   - 백업 코드로 지운 뒤 되살리기
   - 병원: 방문 전 전화 확인 안내, 응급실 119 우선·직통 전화 단추 없음, 전화번호 불일치 1곳 제외(자료가 있을 때)
   시험 자료: 급식·병원이 공개된 시험 data/ 가 있을 때만 화면 확인(없으면 건너뜀). */
const { test, expect } = require("@playwright/test");
const fs = require("fs"), path = require("path");
const DATA = (g, f) => path.join(__dirname, "..", "..", "data", g, f);
const hasMeals = (g) => fs.existsSync(DATA(g, "meals.json"));
const hasHosp = (g) => fs.existsSync(DATA(g, "hospitals.json"));

async function noOutside(page) { await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort()); }

/* 208e(대표 결정 df0a48·d2a2f0): 오픈판은 알레르기 기능을 끄고 백업 범위를 줄였으므로, 205의 알레르기 저장·백업 시험은 tests/e2e/al208e.spec.js 로 바뀜. */

test("205 병원: 방문 전 전화 안내 · 응급실 119 우선·직통 전화 없음 · 불일치 1곳 제외", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  test.skip(!hasHosp("yuseong"), "시험 data 에 병원 없음");
  await noOutside(page);
  await page.goto(`/yuseong/#hosp`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(800);
  await expect(page.locator(".hs-call-first")).toContainText("방문 전 꼭 전화로 확인하세요");
  await expect(page.locator("body")).not.toContainText("도안누리소아청소년과의원");
  await page.locator("button:has-text('응급실')").first().click(); await page.waitForTimeout(500);
  await expect(page.locator(".er-first")).toContainText("응급상황은 먼저 119에 전화하세요");
  await expect(page.locator(".er-first")).toContainText("위치 참고용");
  const telInRows = await page.locator(".lift a[href^='tel:']:not([href='tel:119'])").count();
  expect(telInRows, "응급실 목록 직통 전화 단추 0").toBe(0);
  await expect(page.locator("body")).not.toContainText("24시간 진료");
  const HJ = JSON.parse(fs.readFileSync(DATA("yuseong", "hospitals.json"), "utf8"));
  if ((HJ.er || []).length) { await page.evaluate((x) => hsSheet(x), HJ.er[0]); await page.waitForTimeout(300); expect(await page.locator("#sheet a[href^='tel:']:not([href='tel:119'])").count(), "응급실 상세 직통 전화 0").toBe(0); }
});

// 303: 행사 화면 — 최근 수집 실패로 비어 있으면 '행사 없음'과 다른 안내, 정상 0건은 기존 '행사 없음', 공연 목록 표시
const { test, expect } = require("@playwright/test");
test.use({ serviceWorkers: "block" });   // 서비스 워커가 자료 요청을 가로채면 가상 자료(page.route)가 안 먹음(bene276 과 같은 처리)
const kst = (ms) => new Date(ms + 9 * 3600000).toISOString().slice(0, 19).replace("T", " ");   // 한국 시각 문자열
const ev = (city, st, at) => JSON.stringify({ updated_at: at || kst(Date.now() - 3600000), source: "공연예술통합전산망", city, lib: [], src_status: st, src_updated: {} });
const one = [{ id: "KPF305907", title: "오즈의 마법사 [대전]", start: "2027-01-02", end: "2027-01-02", place: "대전 서구 관저문예회관", time: "", grade: "아동공연", price: "", free: false, kind: "뮤지컬", src: "kopis", link: "https://www.kopis.or.kr/", img: "" }];
async function open(page, body) {
  await page.route(/goatcounter\.com|gc\.zgo\.at|raw\.githubusercontent\.com/, (r) => r.abort());
  await page.route(/\/_status\.json/, async (r) => { const res = await r.fetch(); const j = await res.json(); j.files = j.files || {}; j.files["events.json"] = Object.assign({}, j.files["events.json"], { published: true, verify_status: "확인 완료", official_verify: "확인 완료" }); await r.fulfill({ response: res, body: JSON.stringify(j) }); });
  await page.route(/\/events\.json/, (r) => r.fulfill({ status: 200, contentType: "application/json", body }));
  try { await page.addInitScript(() => { try { localStorage.removeItem("edu.events"); } catch (e) {} }); } catch (e) {}
  await page.goto("/djseogu/#events");
}
test.describe("303 행사 화면", () => {
  test.beforeEach(({}, info) => test.skip(info.project.name !== "폰390", "한 번만"));
  test("307 출처 줄 — KOPIS만 받았으면 관광공사·문화포털을 적지 않음", async ({ page }) => { await open(page, ev(one, { kopis: "정상 1건" })); const f = page.locator(".foot").last(); await expect(f).toContainText("공연예술통합전산망(KOPIS)", { timeout: 15000 }); await expect(f).not.toContainText("한국관광공사"); await expect(f).not.toContainText("문화포털"); });
  test("307 출처 줄 — 관광공사 자료가 있으면 함께 적음", async ({ page }) => { await open(page, ev([Object.assign({}, one[0], { id: "T1", src: "tour" })], { kopis: "정상 0건", tour: "정상 1건" })); const f = page.locator(".foot").last(); await expect(f).toContainText("한국관광공사", { timeout: 15000 }); await expect(f).toContainText("공연예술통합전산망(KOPIS)"); });
  test("공연 1건 표시", async ({ page }) => { await open(page, ev(one, { kopis: "정상 1건" })); await expect(page.locator("#view")).toContainText("오즈의 마법사", { timeout: 15000 }); });
  test("정상 0건 → '행사가 아직 없어요'", async ({ page }) => { await open(page, ev([], { kopis: "정상 0건" })); await expect(page.locator("#view")).toContainText("가족 행사가 아직 없어요", { timeout: 15000 }); });
  test("수집 실패로 비어 있음 → '불러오지 못했어요'", async ({ page }) => { await open(page, ev([], { kopis: "실패" })); await expect(page.locator("#view")).toContainText("불러오지 못했어요", { timeout: 15000 }); await expect(page.locator("#view")).not.toContainText("가족 행사가 아직 없어요", { timeout: 15000 }); });
  test("303 v04 정상 0건이지만 자료가 3일 전 것(지난 공개본 유지) → '불러오지 못했어요'", async ({ page }) => { await open(page, ev([], { kopis: "정상 0건" }, kst(Date.now() - 3 * 86400000))); await expect(page.locator("#view")).toContainText("불러오지 못했어요", { timeout: 15000 }); });
});

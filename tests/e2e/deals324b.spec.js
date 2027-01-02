// 324b(대표 갤럭시 확인 2027-01-02 11:16): '전체 메뉴'에서 동네 할인 단추를 눌러 들어가는 길. 공개(검문 통과)일 때만 단추, 비공개면 단추·준비 중 칸 모두 없음(301 결정 유지). 운영·data/ 변경 없음
const { test, expect } = require("@playwright/test");
const fs = require("fs"), path = require("path");
const ROOT = path.resolve(__dirname, "../..");
const DEALS = fs.readFileSync(path.join(ROOT, "staging/324/djseogu/deals.json"), "utf8");
const BASE = JSON.parse(fs.readFileSync(path.join(ROOT, "data/djseogu/_status.json"), "utf8"));
test.use({ serviceWorkers: "block" });
async function open(page, pub) {
  const st = JSON.parse(JSON.stringify(BASE)); st.files = st.files || {};
  st.files["deals.json"] = Object.assign({}, st.files["deals.json"] || {}, { published: !!pub });
  await page.route(/goatcounter|gc\.zgo\.at/, (r) => r.abort());
  await page.route(/raw\.githubusercontent\.com\/.+\/data\/djseogu\/(.+)$/, (r) => {
    const f = r.request().url().split("/").pop().split("?")[0];
    if (f === "_status.json") return r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(st) });
    if (f === "deals.json") return r.fulfill({ status: 200, contentType: "application/json", body: DEALS });
    return r.continue();
  });
  await page.goto("/djseogu/#my");
  await expect(page.locator("#view")).toContainText("전체 메뉴", { timeout: 15000 });
}
test.describe("324b 전체 메뉴 → 동네 할인", () => {
  test("공개 상태: 전체 메뉴에 동네 할인 단추 → 눌러서 동네 할인 화면", async ({ page }) => {
    await open(page, true);
    const tile = page.locator("#view button.mtile", { hasText: "동네" });
    await expect(tile).toHaveCount(1);
    await expect(tile).not.toHaveClass(/mtile-soon/);
    await tile.click();
    await expect(page).toHaveURL(/#deals$/);
    await expect(page.locator("#view")).toContainText("동네 할인", { timeout: 15000 });
  });
  test("비공개 상태: 단추도 '준비 중' 칸도 없음(301 유지)", async ({ page }) => {
    await open(page, false);
    await expect(page.locator("#view button.mtile", { hasText: "동네" })).toHaveCount(0);
    await expect(page.locator("#view .soon-head")).toHaveCount(0);
  });
});

// 322b(대표 갤럭시 확인 2027-01-02 11:16): '전체 메뉴'에서 체육센터 단추를 눌러 들어가는 길. 공개(검문 통과)일 때만 단추, 비공개면 단추·준비 중 칸 모두 없음(301 결정 유지)
const { test, expect } = require("@playwright/test");
const fs = require("fs"), path = require("path");
test.use({ serviceWorkers: "block" });
const fx = fs.readFileSync(path.join(__dirname, "..", "fixtures", "sports308", "유성", "sports.json"), "utf8");
async function open(page, pub) {
  await page.route(/goatcounter\.com|gc\.zgo\.at|raw\.githubusercontent\.com|map\.naver\.com/, (r) => r.abort());
  await page.route(/\/_status\.json/, async (r) => { const res = await r.fetch(); const j = await res.json(); j.files = j.files || {};
    j.files["sports.json"] = Object.assign({}, j.files["sports.json"], pub ? { published: true, verify_status: "확인 완료", official_verify: "확인 완료", auto_check: "통과" } : { published: false, auto_check: "검사 안 함(비공개 등급)" });
    await r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(j) }); });
  await page.route(/\/sports\.json/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: fx }));
  await page.goto(`/yuseong/#my`);
  await expect(page.locator("#view")).toContainText("전체 메뉴", { timeout: 15000 });
}
test.describe("322b 전체 메뉴 → 체육센터", () => {
  test("공개 상태: 전체 메뉴에 체육센터 단추 → 눌러서 체육센터 화면", async ({ page }) => {
    await open(page, true);
    const tile = page.locator("#view button.mtile", { hasText: "체육" });
    await expect(tile).toHaveCount(1);
    await expect(tile).not.toHaveClass(/mtile-soon/);
    await tile.click();
    await expect(page).toHaveURL(/#sports$/);
    await expect(page.locator("#view")).toContainText("공공 체육센터", { timeout: 15000 });
  });
  test("비공개 상태: 단추도 '준비 중' 칸도 없음(301 유지)", async ({ page }) => {
    await open(page, false);
    await expect(page.locator("#view button.mtile", { hasText: "체육" })).toHaveCount(0);
    await expect(page.locator("#view .soon-head")).toHaveCount(0);
  });
});

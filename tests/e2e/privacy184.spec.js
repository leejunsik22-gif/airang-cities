/* 184: 개인정보 처리방침(초안) 화면 자동 검사 (2026-11-28, 클로드) — 가상 자료 없음, 통계는 가짜로 받아 기록만 */
const { test, expect } = require("@playwright/test");
const GU = ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"];
const GCF = require("./_gcfake");
const FAKE = GCF.BODY;
test.beforeEach(async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "기능 시험 — 폰390에서 한 번만");
  await GCF.collect(page);
  await page.route(/gc\.zgo\.at\/count\.js/, (r) => r.fulfill({ status: 200, contentType: "text/javascript", body: FAKE }));
  await page.route(/goatcounter\.com/, (r) => r.abort());
  await page.route(/raw\.githubusercontent\.com/, (r) => r.abort());
});
async function settle(page) { await page.waitForLoadState("networkidle"); await page.waitForTimeout(1000); }
for (const key of GU) {
  test(`${key}: 이용 안내 → 처리방침(초안) 12개 항목·곁나루/효숲 구분·확인 필요 표시`, async ({ page }) => {
    await page.goto(`/${key}/#about`); await settle(page);
    await page.getByRole("button", { name: "개인정보 처리방침 전체 보기" }).click(); await settle(page);
    const v = await page.locator("#view").innerText();
    expect(v).not.toContain("초안"); expect(v).not.toContain("〔");   /* 219: 확정판 — 초안 띠·노란 확인 칸 없음 */
    for (let i = 1; i <= 12; i++) expect(v, `${i}번 항목`).toMatch(new RegExp(`${i}\\. `));
    expect(v).toContain("곁나루"); expect(v).toContain("효숲");
    /* 200: B안 문구 → 208i(대표 결정 4f4cc8): 아이 정보는 기기에만, 운영자는 받지 않음 */
    if (/const KID_OFF = true;/.test(require("fs").readFileSync(require("path").resolve(__dirname, "../../app/index.html"), "utf8"))) expect(v).toContain("아이 정보(이름·별명·학교·학년·알레르기·학원 등)를 받지 않아요");
    else { expect(v).toContain("서버로 보내거나 저장하지 않아요"); expect(v).toContain("이 휴대폰 브라우저 안에만"); }
    expect(v).not.toContain("알레르기 확인 카드");
    /* 208e(대표 결정 ac3605 12-13 18:27): 실명 대신 회사 이름 '곁나루'만 — 성명 빈칸 문구 없음, 보호 담당·전용 메일 표시 */
    /* 208i-p(91cfd7): 대표 성명은 반영 직전 대표가 입력 — 지금은 노란 확인 칸 */
    expect(v).toContain("개인 이준식"); expect(v).not.toContain("곁나루 개인정보 담당");
    expect(v).toContain("hyoforest.kr@gmail.com");
    expect(v).not.toContain("사업자등록번호 /");
    expect(await page.content()).not.toMatch(/leejunsik22@gmail|010-\d{3,4}-\d{4}/);
    const sent = await page.evaluate(() => (window.__gc || []).map((o) => o.path));
    expect(sent).toContain("/privacy");
  });
}
test.describe("글자 400%", () => {
  test.use({ viewport: { width: 103, height: 229 }, deviceScaleFactor: 10.5, isMobile: true, hasTouch: true });
  test("처리방침·이용 안내 가로 넘침 없음", async ({ page }) => {
    const over = {};
    for (const r of ["privacy", "about"]) { await page.goto(`/yuseong/#${r}`); await settle(page); over[r] = await page.evaluate(() => document.scrollingElement.scrollWidth - document.scrollingElement.clientWidth); }
    expect(Object.values(over).every((x) => x <= 2), JSON.stringify(over)).toBe(true);
  });
});

// 294: 설치한 앱 범위를 사이트 전체("/")로 — 다른 구로 가도 앱 안에서 띠(X 표시줄) 없이 이동.
// 앱 고유값(id)은 정하지 않아 기본값 = 시작 주소(/구/)로 남음 → 이미 설치한 앱이 '같은 앱'으로 유지됨.
const { test, expect } = require("@playwright/test");
const GUS = ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"];
test.describe("294 설치 앱 범위", () => {
  for (const g of GUS) {
    test(`294 ${g}: scope "/" · start_url "./" · id 없음 · 시작 주소는 자기 구`, async ({ page }, info) => {
      test.skip(info.project.name !== "폰390", "한 기기면 충분");
      await page.goto(`/${g}/`);
      const href = await page.locator('link[rel="manifest"]').getAttribute("href");
      const url = new URL(href, page.url()).href;
      const m = await (await page.request.get(url)).json();
      expect(m.scope).toBe("/");
      expect(m.start_url).toBe("./");
      expect(m.id).toBeUndefined();
      expect(new URL(m.start_url, url).pathname).toBe(`/${g}/`);
      expect(m.display).toBe("standalone");
    });
  }
});

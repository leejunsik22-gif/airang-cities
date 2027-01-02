// 324 동네 할인(공식) 시험 화면 v01 (2027-01-02)
// 운영에서 deals.json 은 공개 금지다. 이 검사에서만 시험 자료(staging/324/djseogu/deals.json)를 '공개된 것처럼' 넣어 화면을 확인한다(운영·data/ 변경 없음).
const { test, expect } = require("@playwright/test");
const fs = require("fs"), path = require("path");
const ROOT = path.resolve(__dirname, "../..");
const DEALS = fs.readFileSync(path.join(ROOT, "staging/324/djseogu/deals.json"), "utf8");
const DJ = JSON.parse(DEALS);
const STATUS = JSON.parse(fs.readFileSync(path.join(ROOT, "data/djseogu/_status.json"), "utf8"));
STATUS.files = STATUS.files || {}; STATUS.files["deals.json"] = Object.assign({}, STATUS.files["deals.json"] || {}, { published: true });

test.use({ serviceWorkers: "block" });

async function routeData(ctxOrPage) {
  await ctxOrPage.route(/goatcounter|gc\.zgo\.at/, (r) => r.abort());
  await ctxOrPage.route(/raw\.githubusercontent\.com\/.+\/data\/djseogu\/(.+)$/, (r) => {
    const f = r.request().url().split("/").pop().split("?")[0];
    if (f === "_status.json") return r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(STATUS) });
    if (f === "deals.json") return r.fulfill({ status: 200, contentType: "application/json", body: DEALS });
    return r.abort();
  });
}
async function open(page) {
  await page.goto("/djseogu/#deals");
  await expect(page.locator("#view")).toContainText("동네 할인");
  await page.waitForFunction(() => typeof DEALS !== "undefined" && DEALS && DEALS.kind === "official");
}

test.describe("324 동네 할인(공식)", () => {
  test.beforeEach(async ({ page }, info) => {
    test.skip(info.project.name !== "폰390", "폰390에서 한 번만");
    await routeData(page);
  });

  test("출처·기준일·확인일이 보이고, 두 자료 탭이 있음", async ({ page }) => {
    await open(page);
    const v = page.locator("#view");
    await expect(v.locator(".dl324-src")).toContainText("기준일");
    const srcTxt = await v.locator(".dl324-src").innerText();
    expect(srcTxt.replace(/[.\s]/g, "-")).toMatch(/2026-?11-?13/);
    await expect(v).toContainText("다자녀 우대");
    await expect(v).toContainText("착한가격업소");
    await expect(v).toContainText("공공데이터포털");
  });

  test("탭 바꾸기: 착한가격업소로 바꾸면 메뉴·가격이 보이고 출처가 행정안전부", async ({ page }) => {
    await open(page);
    await page.evaluate(() => pickDealSrc("good"));
    const v = page.locator("#view");
    await expect(v.locator(".dl324-src")).toContainText("행정안전부");
    await expect(v.locator(".dl324-card").first()).toContainText("🍽️");
  });

  test("업종 거르기: 칩을 누르면 그 업종 카드만 남음", async ({ page }) => {
    await open(page);
    const cat = await page.evaluate(() => { const c = {}; DEALS.items.filter((x) => x.src === "kkum").forEach((x) => (c[x.cat] = (c[x.cat] || 0) + 1)); return Object.entries(c).sort((a, b) => b[1] - a[1])[0]; });
    await page.evaluate((c) => pickDealOc(c), cat[0]);
    const tags = await page.locator(".dl324-card .dl324-cat").allInnerTexts();
    expect(tags.length).toBeGreaterThan(0);
    expect(new Set(tags.map((t) => t.trim()))).toEqual(new Set([cat[0]]));
  });

  test("검색(한글 조합 입력): 한 글자씩 쳐도 입력이 끊기지 않고 결과가 걸러짐", async ({ page }) => {
    await open(page);
    const name = DJ.items.find((x) => x.src === "kkum").name;
    const q = name.slice(0, 2);
    const inp = page.locator("#dlq");
    await inp.click();
    await page.keyboard.insertText(q[0]);
    await page.keyboard.insertText(q[1]);
    await page.waitForTimeout(600);
    await expect(page.locator("#dlq")).toHaveValue(q);
    await expect(page.locator("#dlq")).toBeFocused();
    await expect(page.locator("#view")).toContainText(name);
  });

  test("지도 연결: 네이버 지도 검색 주소로 새 창", async ({ page }) => {
    await open(page);
    const a = page.locator(".dl324-card a[href*='map.naver.com']").first();
    await expect(a).toHaveAttribute("target", "_blank");
    const href = await a.getAttribute("href");
    expect(href).toMatch(/^https:\/\/map\.naver\.com\/p\/search\//);
  });

  test("개인 휴대폰 번호 없음 · 다른 구 주소 섞임 없음(화면·자료 둘 다)", async ({ page }) => {
    await open(page);
    expect(DEALS).not.toMatch(/01[016789][-\s.]?\d{3,4}[-\s.]?\d{4}/);
    const other = DJ.items.filter((x) => /(대전(광역시)?\s*)?(동구|중구|유성구|대덕구)\s/.test(x.addr) && !/서구/.test(x.addr));
    expect(other.map((x) => x.name)).toEqual([]);
    await page.evaluate(() => { dlMore = 9999; pickDealSrc("kkum"); });
    const txt = await page.locator("#view").innerText();
    expect(txt).not.toMatch(/01[016789]-\d{3,4}-\d{4}/);
  });

  test("더 보기: 처음엔 30개, 누르면 늘어남", async ({ page }) => {
    await open(page);
    expect(await page.locator(".dl324-card").count()).toBeLessThanOrEqual(30);
    const more = page.locator("#view button", { hasText: "더 보기" });
    if (await more.count()) { await more.first().click(); expect(await page.locator(".dl324-card").count()).toBeGreaterThan(30); }
  });
});

test.describe("324 @글자크게 동네 할인", () => {
  for (const z of [2, 3]) {
    test(`글자 ${z * 100}%: 가로 밀림 없음·카드 글자 안 잘림`, async ({ browser }, info) => {
      test.skip(info.project.name !== "폰390", "폰390에서 한 번만");
      const baseURL = info.project.use.baseURL;
      const ctx = await browser.newContext({ baseURL, viewport: { width: Math.round(412 / z), height: Math.round(915 / z) }, deviceScaleFactor: 2.625 * z, isMobile: true, hasTouch: true, locale: "ko-KR", serviceWorkers: "block" });
      await routeData(ctx);
      const page = await ctx.newPage();
      await page.goto(`/djseogu/?z=${z}#deals`);
      await page.waitForFunction(() => typeof DEALS !== "undefined" && DEALS && DEALS.kind === "official");
      for (const s of ["kkum", "good"]) {
        await page.evaluate((x) => pickDealSrc(x), s);
        const r = await page.evaluate(() => {
          const over = document.documentElement.scrollWidth > innerWidth + 2;
          const cut = [...document.querySelectorAll(".dl324-card, .dl324-src, .dl324-chips button")].filter((e) => e.scrollWidth > e.clientWidth + 2).length;
          const inp = document.querySelector("#dlq"); const lab = inp && inp.closest("label");
          const iw = inp && lab ? inp.getBoundingClientRect().width / lab.getBoundingClientRect().width : 1;
          return { over, cut, iw };
        });
        expect(r.over, `${s} 가로 밀림`).toBe(false);
        expect(r.cut, `${s} 잘린 칸 수`).toBe(0);
        expect(r.iw, `${s} 검색 입력 폭 비율`).toBeGreaterThanOrEqual(0.5);
      }
      await ctx.close();
    });
  }
});

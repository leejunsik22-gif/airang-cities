// 276 혜택 화면(가상 자료) — 복지로 최신 내용 안내, 옛 수집본 '&amp;' 링크 바로잡기, 구 사업 전화 버튼, 글자 확대 때 가로 밀림 없음
// 혜택은 아직 공개 보류라, 이 시험은 _status·benefits.json 을 가상 자료로 바꿔 화면만 본다(실제 자료·외부 접속 없음).
const ST287 = JSON.parse(require("fs").readFileSync(require("path").join(__dirname, "..", "..", "data", "yuseong", "_status.json"), "utf8")).files;   /* 287 v2: 검문은 허용 목록 — 실제 공개 상태를 바탕에 깔고 시험할 자료만 바꿈 */
const { test, expect } = require("@playwright/test");

test.use({ serviceWorkers: "block" });   // 서비스 워커가 자료 요청을 가로채면 가상 자료(page.route)가 안 먹어 결과가 들쭉날쭉함

async function noOutside(page) { await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort()); }
const BENE = {
  city: "가상구", updated: "2026-12-24 09:00", src: { nat: true, local: 1 },
  items: [
    { id: "WLF_T1", n: "가상 출산장려금", sum: "가상 요약", org: "대전광역시 유성구 가상과", life: ["임신·출산"], tgt: [], theme: [], cyc: "1회성", kind: "현금지급",
      tel: "042-000-0000", telTxt: "가상과 042-000-0000", online: false, apply: "방문", scope: "local", start: "2026-01-01", end: "2099-12-31",
      link: "https://www.bokjiro.go.kr/ssis-tbu/twataa/wlfareInfo/moveTWAT52011M.do?wlfareInfoId=WLF_T1&amp;wlfareInfoReldBztpCd=02" },
    { id: "WLF_T2", n: "가상 나라 혜택", sum: "가상 요약 둘", org: "가상부", life: ["아동"], tgt: [], theme: [], cyc: "년", kind: "", tel: "", telTxt: "", online: true, apply: "", scope: "nat",
      link: "https://www.bokjiro.go.kr/ssis-tbu/twataa/wlfareInfo/moveTWAT52011M.do?wlfareInfoId=WLF_T2&wlfareInfoReldBztpCd=01" },
    /* 276 v2: 시행 종료일이 지난 가상 사업 — 화면에 나오면 안 됨 */
    { id: "WLF_T3", n: "가상 종료된 사업", sum: "끝난 사업", org: "대전광역시 유성구 가상과", life: ["영유아"], tgt: [], theme: [], cyc: "1회성", kind: "", tel: "042-000-0003", telTxt: "", online: false, apply: "방문", scope: "local",
      start: "2020-01-01", end: "2020-12-31", link: "https://www.bokjiro.go.kr/ssis-tbu/twataa/wlfareInfo/moveTWAT52011M.do?wlfareInfoId=WLF_T3&wlfareInfoReldBztpCd=02" },
    /* 276 v3: 시작일만 있는 시 사업(실제 수집본 대부분이 이 모양) · 종료일만 있는 사업 · 날짜 없는 사업 */
    { id: "WLF_T4", n: "가상 시작만 사업", sum: "시작일만", org: "대전광역시 가상과", life: ["아동"], tgt: [], theme: [], cyc: "", kind: "", tel: "", telTxt: "", online: false, apply: "", scope: "sido", start: "2023-03-01" },
    { id: "WLF_T5", n: "가상 끝만 사업", sum: "종료일만", org: "가상부", life: ["아동"], tgt: [], theme: [], cyc: "", kind: "", tel: "", telTxt: "", online: false, apply: "", scope: "nat", end: "2099-06-30" },
    { id: "WLF_T6", n: "가상 날짜없는 사업", sum: "날짜 없음", org: "가상부", life: ["아동"], tgt: [], theme: [], cyc: "", kind: "", tel: "", telTxt: "", online: false, apply: "", scope: "nat", start: "", end: "" },
  ],
};
async function openBene(page) {
  await noOutside(page);
  await page.route(/_status\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ files: { ...ST287, "benefits.json": { published: true } } }) }));
  await page.route(/benefits\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(BENE) }));
  await page.goto("/yuseong/?t=bene276#bene"); await page.waitForLoadState("networkidle");
  await expect(page.locator("#view")).toContainText("가상 출산장려금");
}

test("276 혜택: 복지로 최신 내용 안내 · 링크 '&amp;' 없음 · 구 사업 전화 버튼", async ({ page }) => {
  await openBene(page);
  await expect(page.locator("#view")).toContainText("'자세히 보기'(복지로)에서 최신 내용을 확인하세요");
  const hrefs = await page.locator("#view a", { hasText: "자세히 보기" }).evaluateAll((as) => as.map((a) => a.getAttribute("href")));
  expect(hrefs.length).toBe(2);
  hrefs.forEach((h) => { expect(h).not.toContain("&amp;"); expect(new URL(h).searchParams.get("wlfareInfoReldBztpCd")).toMatch(/^0[12]$/); });
  await expect(page.locator("#view a[href='tel:042-000-0000']")).toHaveCount(1);
});

for (const scale of [1.5, 2, 3]) {
  test(`276 혜택: 글자 ${scale * 100}% 가로 밀림·안내 글 잘림 없음`, async ({ page }) => {
    await openBene(page);
    await page.evaluate((z) => { const els = [...document.querySelectorAll("body *")], px = els.map((e) => parseFloat(getComputedStyle(e).fontSize)); els.forEach((e, i) => { e.style.fontSize = px[i] * z + "px"; }); }, scale);
    const r = await page.evaluate(() => {
      const de = document.documentElement, box = [...document.querySelectorAll("#view div")].find((d) => d.textContent.includes("최신 내용을 확인하세요") && d.children.length <= 3);
      return { over: de.scrollWidth - de.clientWidth, boxOver: box ? box.scrollWidth - box.clientWidth : -1, boxRight: box ? box.getBoundingClientRect().right - de.clientWidth : 99 };
    });
    expect(r.over, "가로 밀림").toBeLessThanOrEqual(2);
    expect(r.boxOver, "안내 상자 안 글이 옆으로 넘침").toBeLessThanOrEqual(2);
    expect(r.boxRight, "안내 상자가 화면 밖으로").toBeLessThanOrEqual(2);
  });
}

test("276 v2 혜택: 시행 종료일 지난 사업은 숨김 · 사업 기간 표시", async ({ page }) => {
  await openBene(page);
  await expect(page.locator("#view")).not.toContainText("가상 종료된 사업");
  await expect(page.locator("#view a[href='tel:042-000-0003']")).toHaveCount(0);
  await expect(page.locator("#view")).toContainText("사업 기간 · 2026-01-01 ~ 2099-12-31");
  await expect(page.locator("#view")).toContainText("1개");   /* 우리 구 혜택 1개(종료 1건 빠짐) */
});

test("276 v3 혜택: 시작일만 있으면 '…부터', 종료일만 있으면 '…까지', 날짜 없으면 기간 줄 없음", async ({ page }) => {
  await openBene(page);
  const card = (name) => page.locator("#view .lift", { hasText: name });
  await expect(card("가상 시작만 사업")).toContainText("사업 기간 · 2023-03-01부터");
  await expect(card("가상 시작만 사업")).not.toContainText("~");
  await expect(card("가상 끝만 사업")).toContainText("사업 기간 · 2099-06-30까지");
  await expect(card("가상 날짜없는 사업")).not.toContainText("사업 기간");
  await expect(card("가상 출산장려금")).toContainText("사업 기간 · 2026-01-01 ~ 2099-12-31");
});

/* 276 v6(피트): 최근 수집에 안 들어와 이전 자료로 보여 주는 도서관은 목록·상세에 마지막 확인일 */
test("276 도서관: 이전 자료로 유지한 곳은 '마지막 확인' 날짜 표시, 새로 확인된 곳은 표시 없음", async ({ page }) => {
  await noOutside(page);
  const LIBS = { updated_at: "2026-12-24 05:40:00", source: "가상", libraries: [
    { name: "가상새도서관", gu: "유성구", status: "none", message: "", rooms: [], link: "", home: "", code: "", addr: "대전광역시 유성구 가상로 1", tel: "", hours: "09:00~18:00", closed: "매주 월요일", seen_at: "2026-12-24" },
    { name: "가상옛도서관", gu: "유성구", status: "none", message: "", rooms: [], link: "", home: "", code: "", addr: "대전광역시 유성구 가상로 2", tel: "", hours: "09:00~18:00", closed: "매주 월요일", seen_at: "2026-12-20", carried: true }] };
  await page.route(/_status\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ files: { ...ST287, "libs.json": { published: true } } }) }));
  await page.route(/libs\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(LIBS) }));
  await page.goto("/yuseong/?t=libs276#library"); await page.waitForLoadState("networkidle");
  const v = page.locator("#view");
  await expect(v).toContainText("가상옛도서관");
  await expect(v).toContainText("마지막 확인 2026-12-20");
  expect(await v.innerText()).not.toMatch(/마지막 확인 2026-12-24/);
});

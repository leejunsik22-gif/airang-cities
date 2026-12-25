// 284 도서관 공휴일: 공휴일에 '공휴일·국경일·법정' 휴관 문구가 있으면 '오늘 휴관일', 확실치 않으면 '오늘 운영 확인 필요', 평일은 그대로 (가상 자료·시계 고정, 외부 접속 없음)
const ST287 = JSON.parse(require("fs").readFileSync(require("path").join(__dirname, "..", "..", "data", "yuseong", "_status.json"), "utf8")).files;   /* 287 v2: 검문은 허용 목록 — 실제 공개 상태를 바탕에 깔고 시험할 자료만 바꿈 */
const { test, expect } = require("@playwright/test");
test.use({ serviceWorkers: "block", timezoneId: "Asia/Seoul" });
const lib = (name, closed) => ({ name, gu: "유성구", status: "none", message: "", rooms: [], link: "", home: "", code: "", addr: "대전광역시 유성구 가상로 " + name.length, tel: "", hours: "09:00~18:00", closed, seen_at: "2026-12-24" });
const LIBS = { updated_at: "2026-12-24 05:40:00", source: "가상", libraries: [
  lib("가상법정도서관", "매주 월요일 / 법정공휴일"), lib("가상요일만도서관", "매주화요일"),
  lib("가상공휴일운영도서관", "매주 월요일 / 공휴일 정상 운영"), lib("가상공휴일제외도서관", "매주 화요일(공휴일 제외)"),
  lib("가상일요일제외도서관", "매주 금요일 / 일요일을 제외한 법정공휴일"),
  lib("가상개방도서관", "매주 월요일 / 1월1일, 설날, 추석당일(단, 일요일을 제외한 정부지정공휴일에는 3, 4층 열람실만 개방)")] };
async function setup(page, iso) {
  await page.clock.setFixedTime(new Date(iso));
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  await page.route(/_status\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ files: { ...ST287, "libs.json": { published: true } } }) }));
  await page.route(/libs\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(LIBS) }));
}
const pill = async (page, name) => (await page.locator("#view button", { hasText: name }).first().innerText());
test("284 성탄절(공휴일): 법정공휴일 문구 → 휴관, 문구 없음·일부 개방 → 확인 필요, '오늘 운영' 없음", async ({ page }) => {
  await setup(page, "2026-12-25T10:00:00+09:00");
  await page.goto("/yuseong/?t=lib284#library"); await page.waitForLoadState("networkidle");
  expect(await pill(page, "가상법정도서관")).toContain("오늘 휴관일");
  expect(await pill(page, "가상요일만도서관")).toContain("오늘 운영 확인 필요");
  expect(await pill(page, "가상개방도서관")).toContain("오늘 운영 확인 필요");
  expect(await page.locator("#view").innerText()).not.toMatch(/오늘 운영\s*$|오늘 운영\n/m);
  await expect(page.locator("#view")).toContainText("오늘 휴관·확인 필요");
});
test("284 평일(12-24 목): 요일 휴관이 아니면 '오늘 운영' 그대로", async ({ page }) => {
  await setup(page, "2026-12-24T10:00:00+09:00");
  await page.goto("/yuseong/?t=lib284b#library"); await page.waitForLoadState("networkidle");
  expect(await pill(page, "가상법정도서관")).toContain("오늘 운영");
  expect(await pill(page, "가상법정도서관")).not.toContain("확인");
});
test("284 v2 학교 방학일(2027-01-12 화, 학교 자료엔 '공휴일'로 섞임)은 도서관 공휴일로 보지 않음 → '오늘 운영'", async ({ page }) => {
  await setup(page, "2027-01-12T10:00:00+09:00");
  await page.goto("/yuseong/?t=lib284c#library"); await page.waitForLoadState("networkidle");
  expect(await pill(page, "가상법정도서관")).toContain("오늘 운영");
  expect(await pill(page, "가상법정도서관")).not.toContain("확인");
});
test("284 v2 대체공휴일(2027-02-09 화)·부처님오신날(2027-05-13 목)은 공휴일로 봄", async ({ page }) => {
  for (const [iso, t, other] of [["2027-02-09T10:00:00+09:00", "b", "오늘 휴관일"], ["2027-05-13T10:00:00+09:00", "c", "오늘 운영 확인 필요"]]) {   /* 02-09 는 화요일이라 '매주화요일' 도서관은 요일 휴관 */
    await setup(page, iso);
    await page.goto(`/yuseong/?t=lib284d${t}#library`); await page.waitForLoadState("networkidle");
    expect(await pill(page, "가상법정도서관")).toContain("오늘 휴관일");
    expect(await pill(page, "가상요일만도서관")).toContain(other);
  }
});
test("284 공휴일 목록 갱신 알림: 2027-11-01 이후엔 2028 월력요항으로 KR_HOLIDAYS 를 늘려야 함", async () => {
  const src = require("fs").readFileSync(require("path").join(__dirname, "../../app/index.html"), "utf8");
  const until = (src.match(/KR_HOLIDAYS_UNTIL = "(\d{4}-\d{2}-\d{2})"/) || [])[1];
  expect(until, "KR_HOLIDAYS_UNTIL 없음").toBeTruthy();
  const left = (new Date(until) - Date.now()) / 864e5;
  expect(left, `공휴일 목록이 ${until} 에 끝남 — 다음 해 월력요항으로 갱신 필요`).toBeGreaterThan(60);
});
test("284 v3 목록 유효기간 뒤(2028-03-07 화, 평일): 공휴일 아님을 확인 못 하므로 '오늘 운영 확인 필요' · 요일 휴관은 그대로 휴관 · 첫 화면 '오늘 여는 도서관'에 안 나옴", async ({ page }) => {
  await setup(page, "2028-03-07T10:00:00+09:00");
  await page.goto("/yuseong/?t=lib284e#library"); await page.waitForLoadState("networkidle");
  expect(await pill(page, "가상법정도서관")).toContain("오늘 운영 확인 필요");
  expect(await pill(page, "가상요일만도서관")).toContain("오늘 휴관일");
  await page.goto("/yuseong/?t=lib284f#home"); await page.waitForLoadState("networkidle");
  expect(await page.locator("#view").innerText()).not.toContain("가상법정도서관");
});
test("284 성탄절 상세 화면도 같은 판정(휴관)", async ({ page }) => {
  await setup(page, "2026-12-25T10:00:00+09:00");
  await page.goto("/yuseong/?t=lib284g#library"); await page.waitForLoadState("networkidle");
  await page.locator("#view button", { hasText: "가상법정도서관" }).first().click();
  await expect(page.locator("#view")).toContainText("오늘 휴관일");
  expect(await page.locator("#view").innerText()).not.toMatch(/오늘 운영(?! 확인| 여부)/);
});
test("284 v4 예외 문구(제미나이): '공휴일 정상 운영'·'(공휴일 제외)'는 확인 필요, '일요일을 제외한 법정공휴일'은 평일 공휴일엔 휴관", async ({ page }) => {
  await setup(page, "2026-12-25T10:00:00+09:00");
  await page.goto("/yuseong/?t=lib284h#library"); await page.waitForLoadState("networkidle");
  expect(await pill(page, "가상공휴일운영도서관")).toContain("오늘 운영 확인 필요");
  expect(await pill(page, "가상공휴일제외도서관")).toContain("오늘 운영 확인 필요");
  expect(await pill(page, "가상일요일제외도서관")).toContain("오늘 휴관일");
});
test.describe("284 v4 해외 시간대 기기(뉴욕, 한국 12-25 10:00 = 뉴욕 12-24 20:00)", () => {
  test.use({ timezoneId: "America/New_York" });
  test("한국 날짜(성탄절)로 판단", async ({ page }) => {
    await setup(page, "2026-12-25T10:00:00+09:00");
    await page.goto("/yuseong/?t=lib284i#library"); await page.waitForLoadState("networkidle");
    expect(await pill(page, "가상법정도서관")).toContain("오늘 휴관일");
  });
});
test("284 v5 겹침(피트 P1-01): 2027-02-09(화·대체공휴일) '매주 화요일(공휴일 제외)' → 확인 필요 · 2027-06-06(일·현충일) '금요일 / 일요일을 제외한 법정공휴일' → 확인 필요", async ({ page }) => {
  await setup(page, "2027-02-09T10:00:00+09:00");
  await page.goto("/yuseong/?t=lib284j#library"); await page.waitForLoadState("networkidle");
  expect(await pill(page, "가상공휴일제외도서관")).toContain("오늘 운영 확인 필요");
  await setup(page, "2027-06-06T10:00:00+09:00");
  await page.goto("/yuseong/?t=lib284k#library"); await page.waitForLoadState("networkidle");
  expect(await pill(page, "가상일요일제외도서관")).toContain("오늘 운영 확인 필요");
});
test("284 v5 평범한 일요일(2026-12-27): '금요일 / 일요일을 제외한 법정공휴일'을 일요일 휴관으로 잘못 읽지 않음 → 운영", async ({ page }) => {
  await setup(page, "2026-12-27T10:00:00+09:00");
  await page.goto("/yuseong/?t=lib284l#library"); await page.waitForLoadState("networkidle");
  expect(await pill(page, "가상일요일제외도서관")).toContain("오늘 운영");
  expect(await pill(page, "가상일요일제외도서관")).not.toContain("확인");
});
test.describe("284 v5 서머타임 시간대(칠레 산티아고, 한국 2027-04-04 00:30)", () => {
  test.use({ timezoneId: "America/Santiago" });
  test("한국 날짜 04-04(일)로 판단 — 일요일 휴관 도서관은 휴관", async ({ page }) => {
    await setup(page, "2027-04-04T00:30:00+09:00");
    const LIB2 = { ...LIBS, libraries: [lib("가상일요휴관도서관", "매주 일요일")] };
    await page.route(/libs\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(LIB2) }));
    await page.goto("/yuseong/?t=lib284m#library"); await page.waitForLoadState("networkidle");
    expect(await pill(page, "가상일요휴관도서관")).toContain("오늘 휴관일");
  });
});
test("284 v5 요일 문구 읽기: '월, 공휴일'은 월요일 휴관 · '공휴일과 일요일이 겹치는 날은 휴원'은 평범한 일요일 운영", async ({ page }) => {
  await setup(page, "2026-12-28T10:00:00+09:00");   /* 월요일 */
  const L = { ...LIBS, libraries: [lib("가상한글자도서관", "월, 공휴일"), lib("가상겹침도서관", "매주 화요일 / 일요일을 제외한 관공서의 공휴일 (※ 관공서의 공휴일과 일요일이 겹치는 날은 휴원)")] };
  await page.route(/libs\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(L) }));
  await page.goto("/yuseong/?t=lib284n#library"); await page.waitForLoadState("networkidle");
  expect(await pill(page, "가상한글자도서관")).toContain("오늘 휴관일");
  await setup(page, "2026-12-27T10:00:00+09:00");   /* 평범한 일요일 */
  await page.route(/libs\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(L) }));
  await page.goto("/yuseong/?t=lib284o#library"); await page.waitForLoadState("networkidle");
  expect(await pill(page, "가상겹침도서관")).toContain("오늘 운영");
  expect(await pill(page, "가상겹침도서관")).not.toContain("확인");
});

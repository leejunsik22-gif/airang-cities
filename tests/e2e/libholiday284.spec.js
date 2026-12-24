// 284 도서관 공휴일: 공휴일에 '공휴일·국경일·법정' 휴관 문구가 있으면 '오늘 휴관일', 확실치 않으면 '오늘 운영 확인 필요', 평일은 그대로 (가상 자료·시계 고정, 외부 접속 없음)
const { test, expect } = require("@playwright/test");
test.use({ serviceWorkers: "block", timezoneId: "Asia/Seoul" });
const lib = (name, closed) => ({ name, gu: "유성구", status: "none", message: "", rooms: [], link: "", home: "", code: "", addr: "대전광역시 유성구 가상로 " + name.length, tel: "", hours: "09:00~18:00", closed, seen_at: "2026-12-24" });
const LIBS = { updated_at: "2026-12-24 05:40:00", source: "가상", libraries: [
  lib("가상법정도서관", "매주 월요일 / 법정공휴일"), lib("가상요일만도서관", "매주화요일"),
  lib("가상개방도서관", "매주 월요일 / 1월1일, 설날, 추석당일(단, 일요일을 제외한 정부지정공휴일에는 3, 4층 열람실만 개방)")] };
async function setup(page, iso) {
  await page.clock.setFixedTime(new Date(iso));
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  await page.route(/_status\.json(\?.*)?$/, (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ files: { "libs.json": { published: true } } }) }));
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

// 293: 학교 일정 '공휴일' — 방학·재량휴업이 모든 학교 공통 공휴일로 보이지 않음, 같은 날 공휴일 이름 하나
const { test, expect } = require("@playwright/test");
test.beforeEach(({}, info) => test.skip(info.project.name !== "폰390", "한 번만"));
test("293 pubHolidays: 관공서 공휴일만, 날짜마다 하나", async ({ page }) => {
  await page.goto("/yuseong/#home"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(500);
  const r = await page.evaluate(() => {
    const raw = DATA.public_holidays || []; const p = pubHolidays();
    return { rawVac: raw.filter(x => /방학/.test(x.name)).length, vac: p.filter(x => /방학|재량|휴업/.test(x.name)).length,
      notOfficial: p.filter(x => x.date <= KR_HOLIDAYS_UNTIL && !KR_HOLIDAYS.has(x.date)).length,
      dup: p.length - new Set(p.map(x => x.date)).size, n: p.length };
  });
  expect(r.vac, "방학·재량휴업이 공통 공휴일에 없음").toBe(0);
  expect(r.notOfficial, "관공서 공휴일 목록 밖 날짜 없음").toBe(0);
  expect(r.dup, "같은 날 공휴일은 하나").toBe(0);
  test.info().annotations.push({ type: "자료", description: `원본 public_holidays 중 방학 ${r.rawVac}건 → 화면 공휴일 ${r.n}건` });
});
test("293 가짜 자료: 겨울방학(공휴일 종류)·설 연휴 변형 → 설날·대체공휴일만", async ({ page }) => {
  await page.goto("/yuseong/#home"); await page.waitForLoadState("networkidle");
  const r = await page.evaluate(() => {
    const keep = DATA.public_holidays;
    DATA.public_holidays = [{ date: "2027-01-11", name: "겨울방학" }, { date: "2027-02-07", name: "설날연휴" }, { date: "2027-02-07", name: "설날" }, { date: "2027-02-07", name: "설 연휴" }, { date: "2027-02-09", name: "대체공휴일" }, { date: "2027-02-10", name: "겨울방학" }, { date: "2027-05-05", name: "어린이날 기념행사" }, { date: "2027-07-17", name: "제헌절" }, { date: "2027-05-01", name: "노동절" }, { date: "2027-03-10", name: "학생회 임원선거" }, { date: "2027-02-09", name: "설날" }, { date: "2027-05-06", name: "어린이날" }];
    const p = pubHolidays().map(x => x.date + " " + x.name); DATA.public_holidays = keep; return p.sort();
  });
  expect(r).toEqual(["2027-02-07 설날", "2027-02-09 대체공휴일", "2027-05-01 노동절", "2027-07-17 제헌절"]);   /* 293 v2: 기념행사·임원선거 제외, 제헌절·노동절 포함 */
});

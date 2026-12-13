/* 199: 아이 화면·학원 상세에서 "앞으로 학원 정보를 모아 보여 드릴 예정" 같은 수집 예고 문구 빼기 (2026-12-08, 클로드)
   근거: 대표 결정 12-04 ③ '통계 전송 제외' · 이용자정보 분리규칙 v2(효숲 아이 개인정보 수집 금지).
   5개 구 빌드 결과(서버가 내주는 페이지 원문)와 실제 화면 글자에 수집 예고 문구가 0건인지, 남겨야 할 안내는 그대로인지 확인한다. 가상 자료만 사용. */
const { test, expect } = require("@playwright/test");
const KO = require("./_kidoff");
const fs = require("fs"), path = require("path");
const ROOT = path.resolve(__dirname, "../..");
const GU = ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"];
const BAD = ["동의한 분들의 학원 정보", "익명 통계로 보여 드릴 예정", "우리 동네 인기 학원"];
test("199 수집 예고 문구 0건 · 기기 저장 안내는 유지 (5개 구)", async ({ page, request }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  test.setTimeout(180000);
  await page.route(/gc\.zgo|goatcounter|raw\.github|fonts\./, (r) => r.abort());
  for (const g of GU) {
    const src = await (await request.get(`/${g}/`)).text();
    for (const b of BAD) expect(src, `${g} 원문: ${b}`).not.toContain(b);
    if (!KO.KID_OFF) {   /* 200: 아이 화면이 쉬는 동안은 이 부분만 건너뜀(원문·학원 상세 검사는 그대로) */
    await page.goto(`/${g}/#kid/new`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(400);
    const t = await page.locator("body").innerText();
    for (const b of BAD) expect(t, `${g} 아이 화면: ${b}`).not.toContain(b);
    expect(t, `${g} 기기 저장 안내`).toContain("학원 정보는 접속한 본인 휴대폰에만 저장돼요");
    expect(t, `${g} 알레르기 안내`).toContain("이 휴대폰에만 저장되고 어디에도 보내지 않아요");
    }
    /* 학원 상세 화면에 직접 들어가서도 확인(피트 HYO-010 Q1 보완) — 그 구 공개 학원 목록의 첫 학원 */
    const id = (JSON.parse(fs.readFileSync(path.join(ROOT, `data/${g}/academies.json`), "utf8")).academies || [])[0]?.id;
    expect(id, `${g} 학원 목록`).toBeTruthy();
    await page.goto(`/${g}/#aca/${id}`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(800);
    const a = await page.locator("body").innerText();
    expect(a, `${g} 학원 상세가 열림`).toContain("수강료");
    for (const b of BAD) expect(a, `${g} 학원 상세: ${b}`).not.toContain(b);
  }
});

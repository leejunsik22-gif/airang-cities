/* 208(HYO-026·027, 대표 12-12 승인): 홈 문구 피트안 · 혜택 탭 숨김 · 응급실 0곳 안내 구분
   공개 상태(_status.json)와 병원 자료를 시험 안에서 가상으로 바꿔 각 경우를 확인한다(실제 자료·운영 변경 없음). */
const { test, expect } = require("@playwright/test");
const { execFileSync } = require("child_process"), os = require("os"), fs = require("fs"), path = require("path");
/* 피트 HYO-028: 응급실 0곳 안내는 실제 검문(gate.py)이 만든 상태 파일 항목으로 시험 */
function gateStatus() {
  const f = path.join(os.tmpdir(), `gate208_${process.pid}.json`);
  execFileSync("python3", [path.join(__dirname, "..", "unit", "gate_baseline_208.py")], { env: Object.assign({}, process.env, { GATE208_DUMP: f }), stdio: "pipe" });
  return JSON.parse(fs.readFileSync(f, "utf8"));
}

async function noOutside(page) { await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort()); }

/* _status.json 을 가로채 공개 여부를 바꾼다: patch = { "meals.json": {published:false}, ... } */
async function patchStatus(page, patch) {
  /* 원격(운영 main) 상태 파일을 읽지 않고 가상 상태를 통째로 준다 — 네트워크에 따라 결과가 흔들리지 않게 */
  const files = JSON.parse(require("fs").readFileSync(require("path").join(__dirname, "..", "..", "data", "yuseong", "_status.json"), "utf8")).files;   /* 287 v2: 허용 목록 — 실제 공개 상태를 바탕에 깔고 바꿀 것만 바꿈 */
  for (const [f, v] of Object.entries(patch)) files[f] = Object.assign({ label: f }, v);
  await page.route(/_status\.json(\?.*)?$/, (route) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ files }) }));
}

test("208 병원 공개·혜택 보류·급식 보류 → 소개 문구에 '급식' 없음, '지금 문 연' 없음", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  await noOutside(page);
  await patchStatus(page, { "hospitals.json": { published: true }, "benefits.json": { published: false }, "meals.json": { published: false } });
  await page.goto("/yuseong/"); await page.waitForLoadState("networkidle");
  await expect(page.locator(".hero-v3 .t3 p, .ttl282 p")).toHaveText("학교·학원·병원, 우리 동네 정보를 한곳에");
  await expect(page.locator(".q-chips .q-chip").first()).toHaveText("소아과 진료시간 보기");
  await expect(page.locator("body")).not.toContainText("지금 문 연");
  await expect(page.locator('nav.nav .navi[data-tab="bene"]')).toBeHidden();
});

test("208 병원 공개·혜택 보류·급식 공개 → '학교·급식·학원·병원'", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  await noOutside(page);
  await patchStatus(page, { "hospitals.json": { published: true }, "benefits.json": { published: false }, "meals.json": { published: true } });
  await page.goto("/yuseong/"); await page.waitForLoadState("networkidle");
  await expect(page.locator(".hero-v3 .t3 p, .ttl282 p")).toHaveText("학교·급식·학원·병원, 우리 동네 정보를 한곳에");
});

test("208 소아과 진료시간 보기 → 소아청소년과 목록, 시간 거르기 없음", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  await noOutside(page);
  await patchStatus(page, { "hospitals.json": { published: true }, "benefits.json": { published: false } });
  await page.goto("/yuseong/"); await page.waitForLoadState("networkidle");
  await page.locator(".q-chips .q-chip", { hasText: "소아과 진료시간 보기" }).click();
  await expect(page).toHaveURL(/#hosp$/);
  const st = await page.evaluate(() => ({ dept: hsDept, of: hsOf, tab: hsTab }));
  expect(st).toEqual({ dept: "소아청소년과", of: "전체", tab: "clinic" });
});

async function erScreen(page, statusPatch) {
  await noOutside(page);
  await patchStatus(page, Object.assign({ "hospitals.json": { published: true }, "benefits.json": { published: false } }, statusPatch));
  /* 시험 data 에 병원 파일이 없을 수 있어 가상 병원 자료를 쓴다(의원 1곳·응급실 0곳) */
  const FAKE = { updated: "2026-12-12", clinics: [{ id: "T1", n: "가상의원", k: "의원", a: "대전광역시 유성구 가상로 1", t: "042-000-0000", y: 36.36, x: 127.35, h: ["", "", "", "", "", "", "", ""], p: "소아청소년과" }], hospitals: [], pharm: [], er: [] };
  await page.route(/hospitals\.json(\?.*)?$/, (route) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(FAKE) }));
  await page.goto("/yuseong/#hosp"); await page.waitForLoadState("networkidle");
  await page.waitForFunction(() => typeof GATE !== "undefined" && GATE);
  /* 병원 자료는 가상 자료를 직접 넣고 그린다(내려받기 순서에 따라 결과가 흔들리지 않게) */
  await page.evaluate((F) => { HOSP = F; hsTab = "er"; hsQ = ""; hsGu = "전체"; viewHosp(); }, FAKE);
}

test("208 응급실 0곳 — 공식 확인 표식 있으면 '등록된 응급실이 없어요(확인일)'", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  const G = gateStatus(); expect(G.confirmed.zero_confirmed.er.confirmed_at).toBe("2026-12-12");
  await erScreen(page, { "hospitals.json": G.confirmed });
  await expect(page.locator(".er-first")).toContainText("응급상황은 먼저 119");
  await expect(page.locator(".er-zero")).toContainText("이 지역에 등록된 응급실이 없어요 (확인일 2026-12-12)");
});

test("208 응급실 0곳 — 표식 없으면(조회 실패 등) '확인 중'", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  const G = gateStatus(); expect(G.unconfirmed.zero_confirmed).toBeUndefined();
  await erScreen(page, { "hospitals.json": G.unconfirmed });
  await expect(page.locator(".er-first")).toContainText("응급상황은 먼저 119");
  await expect(page.locator(".er-zero")).toContainText("지역 응급실 정보 확인 중");
  await expect(page.locator(".er-zero")).not.toContainText("없어요");
});

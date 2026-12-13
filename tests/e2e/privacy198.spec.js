/* 198: 진짜 통계 스크립트로 보낸 요청까지 확인 (2026-12-04, 클로드 — 3AI HYO-006 피트 보완 R2·R3, 새 기능 없음)
   privacy197 흐름(아이 등록·학원·저장·수정·재접속·삭제)을 그대로 쓰고 다음을 더한다.
   ① 가짜 통계 함수 대신 GoatCounter 공개 소스의 count.js(tests/fixtures/goatcounter_count.js)를 그대로 실행하고,
      그 스크립트가 만드는 통계 요청(주소·본문·요청 머리글)을 모두 기록한다. 바깥으로는 실제로 아무것도 나가지 않는다(가로채서 204).
   ② 알레르기 2개 고르기, 개인 일정 등록·수정·삭제.
   ③ 같은 서버(시험 서버) 요청까지 포함한 모든 요청의 주소·본문·머리글에서 금지 값 검사.
   시험 서버가 localhost 라 count.js 의 '로컬 제외'만 allow_local 로 끈다(운영과 다른 점은 이것 하나). */
const { test, expect } = require("@playwright/test");
const KO = require("./_kidoff");
const fs = require("fs"), path = require("path");
const GU = ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"];
const NAME = "가상아이별명Z", EVT = "가상일정제목Q", EVT2 = "가상일정수정W";
const COUNT_JS = fs.readFileSync(path.join(__dirname, "..", "fixtures", "goatcounter_count.js"), "utf8");
const OK_PATH = /^\/(|home|about|acas|ad|admin|bene|books|deals|elite|events|hosp|jobs|kinders|library|my|news|premium|region|saved|schools|sports|find|myev|move|기타|kid\/new|kid\/edit|aca|school|kinder)$/;

test("198 진짜 통계 스크립트 — 아이·학원·알레르기·개인 일정 정보가 어떤 요청에도 0건 (5개 구)", async ({ page }, info) => {
      test.skip(KO.KID_OFF, KO.WHY);
  test.skip(info.project.name !== "폰390", "한 번만");
  test.setTimeout(480000);
  const reqs = [], gcHits = [];
  page.on("request", (q) => reqs.push({ url: q.url(), method: q.method(), body: q.postData() || "", headers: q.headers() }));
  /* Playwright 는 나중에 등록한 가로채기가 먼저 적용됨: 막기 → 통계 응답 → count.js 순서로 등록 */
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  await page.route(/goatcounter\.com\//, (r) => r.fulfill({ status: 204, body: "" }));
  await page.route("https://gc.zgo.at/count.js", (r) => r.fulfill({ status: 200, contentType: "application/javascript", body: COUNT_JS }));
  await page.addInitScript(() => { window.goatcounter = { allow_local: true }; });
  page.on("dialog", (d) => d.accept());
  const picked = [], scs = [], alNames = [];
  for (const g of GU) {
    await page.goto(`/${g}/`); await page.waitForLoadState("networkidle");
    await page.evaluate(() => { localStorage.setItem(NS + "edu.installDone", "1"); });
    await page.waitForFunction(() => window.goatcounter && typeof window.goatcounter.count === "function", null, { timeout: 15000 });
    const AC = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "data", g, "academies.json"), "utf8")).academies;
    const uniq = AC.filter((a) => AC.filter((b) => b.n === a.n).length === 1);
    const [a1, a2] = [uniq[0], uniq[1]].map((a) => ({ id: a.id, n: a.n }));
    const SC = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "data", g, "latest.json"), "utf8")).schools.find((x) => /초등학교$/.test(x.name));
    picked.push(a1.id, a2.id); scs.push(SC.code);
    /* 1. 등록: 별명·학교·학년·알레르기 2개·학원 → 저장 */
    await page.goto(`/${g}/#kid/new`); await page.waitForSelector("#kname");
    await page.fill("#kname", NAME);
    await page.fill("#kq", SC.name); await page.waitForTimeout(400);
    await page.locator(`[onclick^="pickKidSchool"]`).first().click(); await page.waitForTimeout(300);
    await page.locator(`[onclick^="pickGrade"]`).first().click(); await page.waitForTimeout(300);
    for (const k of [0, 2]) { const b = page.locator(`[onclick^="pickAl"]`).nth(k); alNames.push((await b.innerText()).trim()); await b.click(); await page.waitForTimeout(200); }
    await page.fill("#aq", a1.n); await page.waitForTimeout(400);
    await page.locator(`#ares [onclick^="pickAca"]`).first().click();
    await page.locator(`button[onclick^="saveKid"]`).first().click(); await page.waitForTimeout(900);
    const kid = await page.evaluate((nm) => (JSON.parse(localStorage.getItem(NS + "edu.kids") || "[]").find((k) => k.name === nm) || {}).id, NAME);
    expect(kid, "아이 저장됨").toBeTruthy();
    /* 2. 수정: 학원 추가 */
    await page.goto(`/${g}/#kid/${kid}`); await page.waitForSelector("#kname");
    await page.fill("#aq", a2.n); await page.waitForTimeout(400);
    await page.locator(`#ares [onclick^="pickAca"]`).first().click();
    await page.locator(`button[onclick^="saveKid"]`).first().click(); await page.waitForTimeout(900);
    /* 3. 개인 일정 등록 → 수정 → 삭제 */
    await page.goto(`/${g}/#myev/new`); await page.waitForSelector("#mytitle");
    await page.fill("#mytitle", EVT); await page.locator('input[type="date"]').first().fill("2026-12-24"); await page.waitForTimeout(300);
    await page.locator(`button[onclick^="saveMyEv"]`).first().click(); await page.waitForTimeout(900);
    const evId = await page.evaluate((t) => (myEvents().find((e) => e.title === t) || {}).id, EVT);
    expect(evId, "개인 일정 저장됨").toBeTruthy();
    await page.goto(`/${g}/#myev/${evId}`); await page.waitForSelector("#mytitle");
    await page.fill("#mytitle", EVT2); await page.locator(`button[onclick^="saveMyEv"]`).first().click(); await page.waitForTimeout(900);
    await page.goto(`/${g}/#myev/${evId}`); await page.waitForSelector("#mytitle");
    await page.locator(`button[onclick^="delMyEv"]`).first().click(); await page.waitForTimeout(900);
    /* 4. 재접속 */
    await page.evaluate(() => localStorage.removeItem(NS + "edu.acaReported"));
    await page.goto(`/${g}/#home`); await page.reload(); await page.waitForLoadState("networkidle"); await page.waitForTimeout(900);
    /* 5. 아이 화면 학원·학교 보기, 삭제 */
    await page.goto(`/${g}/#aca/${a1.id}`); await page.waitForTimeout(700);
    await page.goto(`/${g}/#school/${SC.code}`); await page.waitForTimeout(700);
    await page.goto(`/${g}/#kid/${kid}`); await page.waitForSelector("#kname");
    await page.locator(`button[onclick^="deleteKid"]`).first().click(); await page.waitForTimeout(900);
  }
  await page.waitForTimeout(1500);
  for (const r of reqs) if (/goatcounter\.com\//.test(r.url)) gcHits.push(r.url);  /* sendBeacon 포함 — 요청 기록에서 모음 */
  fs.mkdirSync("test-results", { recursive: true });
  const dec = (u) => { try { return decodeURIComponent(u); } catch (e) { return u; } };
  const parsed = gcHits.map((u) => { const q = new URL(u).searchParams; return { p: q.get("p"), t: q.get("t"), e: q.get("e"), r: q.get("r"), q: q.get("q"), keys: [...q.keys()].sort().join(",") }; });
  fs.writeFileSync(path.join("test-results", "privacy198_requests.json"), JSON.stringify({ count_js_sha256: require("crypto").createHash("sha256").update(COUNT_JS).digest("hex"), gcHits, parsed, alNames, reqs }, null, 1));
  expect(gcHits.length, "진짜 스크립트가 통계 요청을 만듦").toBeGreaterThan(20);
  const allText = reqs.map((r) => dec(r.url) + " " + dec(r.body) + " " + JSON.stringify(r.headers)).join("\n");
  for (const bad of [NAME, EVT, EVT2, "학원등록", "QUJDREVG"]) expect(allText, bad).not.toContain(bad);
  for (const p of parsed) {
    const blob = [p.p, p.t, p.e, p.r, p.q].join(" ");
    for (const id of picked) expect(blob, "학원 번호 " + id).not.toMatch(new RegExp(`(^|[^0-9A-Za-z])${id}([^0-9A-Za-z]|$)`));
    for (const c of scs) expect(blob, "학교 번호 " + c).not.toContain(c);
    for (const a of alNames) expect(blob, "알레르기 " + a).not.toContain(a);
    if (!p.e) expect(p.p, "허용 화면 이름").toMatch(OK_PATH);
  }
});

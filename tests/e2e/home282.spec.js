/* 282(대표 12-25 · 피트 최종 권고 '나 안 기반 기능 중심 혼합형' · v31 마을 그림 기준): 새 홈 시험.
   - 마을 그림 건물 표지 6개를 하나씩 눌러 해당 기존 화면으로 가는지(표지마다 1건)
   - 표지에 없는 메뉴만 아래 메뉴에(같은 곳 두 번 없음) · 준비 중 표시 · 오늘 한눈에 · 설치 단추
   - 알레르기 경고(빨강·주황·확인 불가)가 첫 화면(하단 탭 위)에 보이는지 — 가상 아이(그림·색만)·가상 급식
   - 360×740 가림 없음 · 가로 넘침 0 · 하단 탭 한 줄 · 옛 로고 없음 · 둘러보기 그림은 단추를 누른 뒤에만 받음
   실제 자료·운영 변경 없음. 외부 연결은 모두 막음. */
const { test, expect } = require("@playwright/test");
const fs = require("fs"), path = require("path");
const DATA = (g, f) => path.join(__dirname, "..", "..", "data", g, f);
const phone = (info) => test.skip(!/^폰/.test(info.project.name), "휴대폰 폭에서");

async function setup(page) {
  await page.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/, (r) => r.abort());
  await page.addInitScript(() => { try { for (const g of ["yuseong", "djdonggu", "djjunggu", "djseogu", "daedeok"]) { localStorage.setItem(g + ":edu.installDone", "1"); localStorage.setItem(g + ":edu.appVer", "1.0.66"); } } catch (e) {} });
}
async function home(page, g = "yuseong") { await page.goto(`/${g}/#home`); await page.waitForLoadState("networkidle"); await page.waitForSelector(".pic282 .p282"); }
const pubStatus = (g) => JSON.parse(fs.readFileSync(DATA(g, "_status.json"), "utf8")).files;
async function addKid(page, al = [1, 2]) {   /* 가상 아이: 그림·색·학교·학년·알레르기 번호만(글자 입력 없음) */
  const L = JSON.parse(fs.readFileSync(DATA("yuseong", "latest.json"), "utf8"));
  const SC = L.schools.find((s) => s.code.trim() && s.level === "초등학교") || L.schools.find((s) => s.code.trim());
  await page.goto("/yuseong/#kid/new"); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
  await page.locator(".kid-pics button").nth(1).click(); await page.locator(".kid-colors button").nth(1).click();
  await page.fill("#kq", SC.name.replace(/\s/g, "").slice(0, 4)); await page.waitForTimeout(400);
  await page.locator(`button.school[onclick*="pickKidSchool('${SC.code}')"]`).first().click(); await page.waitForTimeout(300);
  await page.locator(`button[onclick="pickGrade(2)"]`).click();
  for (const n of al) await page.locator(`button[onclick="pickAl(${n})"]`).click();
  await page.locator("button", { hasText: "등록하기" }).click(); await page.waitForTimeout(500);
  return SC;
}
async function navTop(page) { return page.evaluate(() => document.querySelector("nav.nav").getBoundingClientRect().top); }

/* ── 표지마다 1건: 아이 없음 ── */
const PINS = [["library", /#library$/, "도서관"], ["school", /#schools$/, "학교"], ["meal", /#schools$/, "학교"], ["culture", /#events$/, "준비 중"], ["hosp", /#hosp$/, "병원"], ["aca", /#acas$/, "학원"]];
for (const [k, url, txt] of PINS) {
  test(`282 표지 '${k}' 누르면 바로 해당 화면`, async ({ page }, info) => {
    phone(info); await setup(page); await home(page);
    const pin = page.locator(`.p282[data-pin="${k}"]`);
    await expect(pin).toBeVisible();
    await pin.click();
    await expect(page).toHaveURL(url);
    await expect(page.locator("#view")).toContainText(txt);
    await expect(page.locator(".pic282")).toHaveCount(0);   /* 홈을 떠났는지 */
  });
}

test("282 표지 학교·급식: 아이가 있으면 그 학교 화면, 급식은 '이번 주 급식' 자리로", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만"); await setup(page);
  const SC = await addKid(page);
  await home(page);
  await page.locator('.p282[data-pin="school"]').click();
  await expect(page).toHaveURL(new RegExp(`#school/${SC.code}$`));
  await home(page);
  await page.locator('.p282[data-pin="meal"]').click();
  await expect(page).toHaveURL(new RegExp(`#school/${SC.code}$`));
  const h = page.locator("#view h2", { hasText: "이번 주 급식" });
  await expect(h).toBeInViewport({ timeout: 5000 });
});

test("282 메뉴: 표지에 없는 것만(같은 곳 두 번 없음) · 준비 중 표시 · 공개 상태와 일치", async ({ page }, info) => {
  phone(info); await setup(page); await home(page);
  const S = pubStatus("yuseong"), soon = (f) => f === "weather.json" || (S[f] && S[f].published === false);   /* 277 되돌림: 날씨는 앱 HOLD_FILES 로 닫힘 */
  const pins = await page.locator(".p282").evaluateAll((a) => a.map((e) => e.dataset.pin));
  const menu = await page.locator(".m282 [data-menu]").evaluateAll((a) => a.map((e) => e.dataset.menu));
  /* 공개 보류 메뉴는 숨김(117·275 규칙), 문화체험·날씨만 '준비 중'으로 보임 */
  const PF = { library: "libs.json", school: "latest.json", meal: "meals.json", hosp: "hospitals.json", aca: "academies.json" }, MF = { kinders: "kinder.json", books: "books.json", bene: "benefits.json" };
  expect(pins).toEqual(["library", "school", "meal", "culture", "hosp", "aca"].filter((p) => p === "culture" || !soon(PF[p])));
  expect(menu).toEqual(["kinders", "books", "bene", "weather"].filter((m) => m === "weather" || !soon(MF[m])));
  /* 표지 = 도서관·학교·급식·문화·병원·학원, 메뉴 = 유치원·인기 도서·혜택·날씨 → 겹침 0 */
  const dest = { library: "library", school: "schools", meal: "meals", culture: "events", hosp: "hosp", aca: "acas" };
  expect(new Set([...pins.map((p) => dest[p]), ...menu]).size).toBe(pins.length + menu.length);
  /* 예전 홈의 반복 메뉴(큰 타일 6칸·'지금 쓸 수 있어요' 카드·행사 사진 띠)는 없음 */
  await expect(page.locator(".home-menu, .svc-card, .banner3, .hero-v3")).toHaveCount(0);
  /* 준비 중 표시가 _status.json 과 같음 */
  const FILE = { library: "libs.json", school: "latest.json", meal: "meals.json", culture: "events.json", hosp: "hospitals.json", aca: "academies.json", kinders: "kinder.json", books: "books.json", bene: "benefits.json", weather: "weather.json" };
  for (const p of pins) expect(await page.locator(`.p282[data-pin="${p}"]`).evaluate((e) => e.classList.contains("soon")), `표지 ${p}`).toBe(!!soon(FILE[p]));
  for (const m of menu) {
    const b = page.locator(`.m282 [data-menu="${m}"]`);
    expect(await b.evaluate((e) => e.classList.contains("soon")), `메뉴 ${m}`).toBe(!!soon(FILE[m]));
    if (soon(FILE[m])) await expect(b).toContainText("준비 중");
  }
  /* 공개 완료 메뉴는 바로 그 화면 */
  for (const [m, url] of [["kinders", /#kinders$/], ["books", /#books$/], ["bene", /#bene$/]]) {
    if (soon(FILE[m])) continue;
    await home(page); await page.locator(`.m282 [data-menu="${m}"]`).click(); await expect(page).toHaveURL(url);
    await expect(page.locator("#view")).not.toContainText("공식 자료를 확인하는 중이에요");
  }
  await home(page); await page.locator('.m282 [data-menu="weather"]').click();
  if (soon("weather.json")) await expect(page.locator("#view")).toContainText("준비 중");
});

test("282 오늘 한눈에(학교 일정·급식) · 설치 단추(새 로고 04 아이콘) · 학교 안 둘러보기 단추", async ({ page }, info) => {
  phone(info); await setup(page);
  await page.addInitScript(() => { try { localStorage.removeItem("yuseong:edu.installDone"); } catch (e) {} });
  await home(page);
  await page.evaluate(() => { const s = document.getElementById("installSheet"); if (s) s.remove(); });
  const t = page.locator("#today282");
  await expect(t.locator("h2")).toHaveText("오늘 한눈에");
  await expect(t.locator('[data-today="school"]')).toContainText("학교 일정");
  await expect(t.locator('[data-today="meal"]')).toContainText("오늘 급식");
  const ib = page.locator(".i282-b");
  await expect(ib).toHaveText("내 휴대폰에 효숲 설치하기");
  expect(await page.locator(".i282 img").getAttribute("src")).toMatch(/^icon-192\.png/);
  await ib.click(); await expect(page.locator("#installSheet")).toBeVisible();
  await page.evaluate(() => closeInstall());
  await expect(page.locator(".tour282")).toHaveText(/학교 안 둘러보기/);
});

/* ── 알레르기 경고: 아이 등록 시 첫 화면에 항상 보임 ── */
async function kidHome(page, meals) {
  const SC = await addKid(page);
  await home(page);
  await page.evaluate(({ code, meals }) => { const t = todayYmd(); MEALS = meals === null ? null : { updated_at: t + " 00:00:00", schools: { [code]: meals.map((m) => [t, ...m]) } }; render(); }, { code: SC.code, meals });
  await page.evaluate(() => window.scrollTo(0, 0));
  return SC;
}
async function visibleAboveNav(page, re) {
  const nt = await navTop(page);
  const box = await page.evaluate((src) => { const re = new RegExp(src); const el = [...document.querySelectorAll("#view span, #view b")].find((e) => re.test(e.textContent) && e.offsetParent); if (!el) return null; const r = el.getBoundingClientRect(); return { top: r.top, bottom: r.bottom }; }, re.source);
  expect(box, `경고 문구 ${re}`).not.toBeNull();
  expect(box.top, "화면 위로 잘리지 않음").toBeGreaterThanOrEqual(0);
  expect(box.bottom, `하단 탭(${nt}) 위에 보임`).toBeLessThanOrEqual(nt);
}
test("282 알레르기 빨강 경고 '⚠️ … 든 메뉴'가 첫 화면(하단 탭 위)에 보임 + 급식 표지 '!' 표시", async ({ page }, info) => {
  phone(info); await setup(page);
  await kidHome(page, [["중식", [["쌀밥", ""], ["계란말이", "1"], ["우유", "2"]], "600"]]);
  await visibleAboveNav(page, /⚠️ .*난류·우유 든 메뉴/);
  await expect(page.locator('.p282[data-pin="meal"]')).toHaveClass(/wn/);
});
test("282 알레르기 주황 '확인 필요'(다른 끼니 같은 음식 번호)가 첫 화면에 보임", async ({ page }, info) => {
  phone(info); await setup(page);
  await kidHome(page, [["조식", [["식빵", "6"]], "300"], ["중식", [["쌀밥", ""], ["계란말이", ""]], "600"], ["석식", [["계란말이", "1"]], "500"]]);
  await visibleAboveNav(page, /확인 필요: 중식 계란말이/);
});
test("282 급식 자료 없음 → '급식 정보 확인 불가'가 첫 화면에 보임", async ({ page }, info) => {
  phone(info); await setup(page);
  await kidHome(page, null);
  await visibleAboveNav(page, /급식 정보 확인 불가/);
});

/* ── 화면 크기 ── */
test("282 360×740: 그림·표지·메뉴가 하단 탭에 가리지 않음 · 표지끼리 안 겹침 · 그림 밖으로 안 나감", async ({ page }, info) => {
  test.skip(info.project.name !== "폰360", "360 폭"); await setup(page);
  await page.setViewportSize({ width: 360, height: 740 });
  await home(page);
  const r = await page.evaluate(() => {
    const nav = document.querySelector("nav.nav").getBoundingClientRect(), pic = document.querySelector(".pic282").getBoundingClientRect();
    const pins = [...document.querySelectorAll(".p282")].map((e) => e.getBoundingClientRect());
    const menu = [...document.querySelectorAll(".m282 [data-menu]")].map((e) => e.getBoundingClientRect());
    let overlap = 0; for (let i = 0; i < pins.length; i++) for (let j = i + 1; j < pins.length; j++) { const a = pins[i], b = pins[j]; if (a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) overlap++; }
    const out = pins.filter((p) => p.left < pic.left - 0.5 || p.right > pic.right + 0.5 || p.top < pic.top - 0.5).length;
    return { navTop: nav.top, menuBottom: Math.max(...menu.map((m) => m.bottom)), tourBottom: document.querySelector(".tour282").getBoundingClientRect().bottom, overlap, out, pinMinH: Math.min(...pins.map((p) => p.height)) };
  });
  console.log("RESULT282 360x740", JSON.stringify(r));
  expect(r.menuBottom, "메뉴 줄 끝이 하단 탭 위").toBeLessThanOrEqual(r.navTop);
  expect(r.tourBottom).toBeLessThanOrEqual(r.navTop);
  expect(r.overlap, "표지 겹침").toBe(0);
  expect(r.out, "그림 밖 표지").toBe(0);
  expect(r.pinMinH, "표지 누르는 곳 44px 이상").toBeGreaterThanOrEqual(44);
});

for (const route of ["#home", "#tour"]) {
  test(`282 가로 넘침 0 (${route}) · 하단 탭 한 줄`, async ({ page }, info) => {
    phone(info); await setup(page);
    await page.goto(`/yuseong/${route}`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
    const r = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
      tops: [...document.querySelectorAll("nav.nav .navi")].filter((b) => !b.hidden && b.offsetParent).map((b) => Math.round(b.getBoundingClientRect().top)) }));
    expect(r.sw, "가로 넘침").toBeLessThanOrEqual(r.cw);
    expect(r.tops.length).toBeGreaterThanOrEqual(4);
    expect(new Set(r.tops).size, "하단 탭 한 줄").toBe(1);
  });
}

test("282 새 로고만(옛 logo-symbol.png·'세 그루' 없음)", async ({ page }, info) => {
  phone(info); await setup(page);
  const req = []; page.on("request", (q) => req.push(q.url()));
  await home(page);
  const html = await page.content();
  expect(html).not.toContain("logo-symbol.png");
  expect(html).not.toContain("세 그루");
  expect(await page.locator(".brand3 img.logo3").getAttribute("src")).toContain("assets/brand/logo-top.webp");
  expect(req.filter((u) => /logo-symbol/.test(u))).toEqual([]);
});

test("282 학교 안 둘러보기: 단추 누르기 전엔 그림을 받지 않음 · 넘겨 보기 · 장소별 실제 화면 연결", async ({ page }, info) => {
  phone(info); await setup(page);
  const req = []; page.on("request", (q) => req.push(q.url()));
  await home(page);
  expect(req.filter((u) => /village28[2678]\/tour-/.test(u)), "홈에서 둘러보기 그림 요청 0").toEqual([]);
  await page.locator(".tour282").click();
  await expect(page).toHaveURL(/#tour$/);
  await expect(page.locator(".tour282v .ai282")).toHaveText("AI로 만든 가상 이미지입니다. 실제 장소나 학교의 모습이 아닙니다.");
  const img = page.locator("#t282img");
  await expect(img).toHaveAttribute("src", /tour-front\.webp$/);
  await page.waitForFunction(() => { const i = document.getElementById("t282img"); return i && i.complete && i.naturalWidth > 0; });
  await page.locator(".t282-a.r").click();
  await expect(img).toHaveAttribute("src", /tour-lobby\.webp$/);
  await expect(page.locator('.t282-rooms [data-room="lobby"]')).toHaveAttribute("aria-pressed", "true");
  for (const [room, url] of [["lunch", /#schools$/], ["lib", /#library$/], ["health", /#hosp$/], ["front", /#schools$/]]) {
    await page.goto("/yuseong/#tour"); await page.waitForLoadState("networkidle");
    await page.locator(`.t282-rooms [data-room="${room}"]`).click();
    await expect(img).toHaveAttribute("src", new RegExp(`tour-${room}\\.webp$`));
    await page.locator("#t282i [data-tour-go]").click();
    await expect(page).toHaveURL(url);
  }
});

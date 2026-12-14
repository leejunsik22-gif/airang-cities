/* 200: H-01 B안(대표 지시 12-08) — 아이 정보 입력·저장·옮기기 차단 확인 (2026-12-08, 클로드)
   확인: ① 5개 구 원본에 KID_OFF ② 아이 추가 단추·화면·내 일정 화면 없음 ③ 새로 저장 0 ④ 예전 저장 자료는 지우지 않고 그대로(읽지도 않음)
   ⑤ #move 옮기기 코드는 받지 않고 주소에서도 지움 ⑥ 바깥 요청에 가상 아이 정보 0 ⑦ 이용자가 두 번 눌렀을 때만 지워짐 ⑧ 좁은 화면 넘침 없음.
   가상 자료만 사용. 통계·외부 글꼴은 막고 요청 주소만 기록. */
const { test, expect } = require("@playwright/test");
const KO = require("./_kidoff");   /* 208i: 아이 정보를 다시 켬(KID_OFF=false) — 차단 확인 시험은 쉼, kid208i 가 대신 확인 */
const GU = ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"];
const FAKE = "가상아이별명";
const KIDS = JSON.stringify([{ id: "k1", name: FAKE, code: "", grade: 2, gy: 2026, color: 0, al: [1], acas: [{ id: "A123", n: "가상학원" }] }]);
const MYEV = JSON.stringify([{ id: "m1", kid: "k1", title: "가상일정제목", start: "2026-12-20", end: "", rep: "none" }]);

test("200 아이 정보 입력·저장·옮기기 차단 · 예전 자료 보존 (5개 구)", async ({ page, request }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  test.skip(!KO.KID_OFF, "208i: 아이 정보 켬(대표 결정 4f4cc8) — kid208i 시험이 대신 확인");
  test.setTimeout(300000);
  const sent = [];
  await page.route(/gc\.zgo|goatcounter|raw\.github|fonts\./, (r) => { sent.push(decodeURIComponent(r.request().url())); r.abort(); });
  page.on("request", (q) => sent.push(decodeURIComponent(q.url()) + " " + (q.postData() || "")));
  for (const g of GU) {
    const src = await (await request.get(`/${g}/`)).text();
    expect(src, `${g} 원본 KID_OFF`).toContain("const KID_OFF = true;");

    /* 예전 자료를 심어 둠(가상) */
    await page.goto(`/${g}/`); await page.waitForLoadState("networkidle");
    await page.evaluate(([k, m]) => { localStorage.setItem(NS + "edu.kids", k); localStorage.setItem(NS + "edu.myEv", m); localStorage.setItem(NS + "edu.installDone", "1"); }, [KIDS, MYEV]);

    /* 홈: 아이 추가 단추·아이 이름 없음 */
    await page.goto(`/${g}/?t=200#home`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(500);
    let t = await page.locator("#view").innerText();
    expect(t, `${g} 홈 아이 추가`).not.toContain("우리 아이 추가");
    expect(t, `${g} 홈 아이 이름`).not.toContain(FAKE);
    expect(await page.locator("#view [onclick*=\"kid/new\"]").count(), `${g} 홈 아이 추가 단추`).toBe(0);

    /* 아이 화면·내 일정 화면 직접 들어가기 → 쉼 안내만, 입력칸 없음 */
    for (const h of ["#kid/new", "#kid/k1", "#kid/new/7000000", "#myev/new", "#myev/m1"]) {
      await page.goto(`/${g}/?t=${encodeURIComponent(h)}${h}`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
      t = await page.locator("#view").innerText();
      expect(t, `${g} ${h} 안내`).toContain("쉬고 있어요");
      expect(await page.locator("#view input, #view textarea, #view select").count(), `${g} ${h} 입력칸`).toBe(0);
      expect(t, `${g} ${h} 아이 이름`).not.toContain(FAKE);
    }

    /* 학교 화면: '이 학교로 아이 추가' 없음 */
    await page.goto(`/${g}/#schools`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
    const sch = page.locator("#view [onclick^=\"go('school/\"]").first();
    if (await sch.count()) { await sch.click(); await page.waitForTimeout(500);
      expect(await page.locator("#view").innerText(), `${g} 학교 화면`).not.toContain("이 학교로 아이 추가"); }

    /* 마이: 쉼 안내 + 예전 자료 안내, 아이 이름은 안 보임 */
    await page.goto(`/${g}/#my`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
    t = await page.locator("#view").innerText();
    expect(t, `${g} 마이 안내`).toContain("쉬고 있어요");
    expect(t, `${g} 마이 예전 자료 안내`).toContain("예전에 이 휴대폰(이 인터넷 창)에 등록한 아이 정보");
    expect(t, `${g} 마이 아이 이름`).not.toContain(FAKE);
    expect(t, `${g} 마이 '아이 정보는 도시마다' 문구`).not.toContain("아이 정보는 도시마다");

    /* 저장 차단·보존: 앱 함수로 저장을 시도해도 바뀌지 않음, 예전 자료 그대로 */
    const st = await page.evaluate(() => { try { saveKids([{ id: "x", name: "새가상" }]); saveMyEvents([{ id: "y", title: "새가상" }]); } catch (e) {}
      return { k: localStorage.getItem(NS + "edu.kids"), m: localStorage.getItem(NS + "edu.myEv"), kids: kids().length, code: moveCode(), has: moveHasData() }; });
    expect(st.k, `${g} 예전 아이 자료 보존`).toBe(KIDS);
    expect(st.m, `${g} 예전 내 일정 보존`).toBe(MYEV);
    expect(st.kids, `${g} 앱이 읽는 아이 수`).toBe(0);
    expect(st.code, `${g} 옮기기 코드`).toBe("");
    expect(st.has, `${g} 옮기기 대상`).toBe(false);

    /* #move 로 들어온 코드: 받지 않고 주소에서 지움 */
    const other = Buffer.from(JSON.stringify({ "edu.kids": JSON.stringify([{ id: "z9", name: "옮긴가상" }]) })).toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
    await page.evaluate(() => localStorage.removeItem(NS + "edu.moved"));
    await page.goto(`/${g}/?t=mv#move=${other}`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(400);
    const mv = await page.evaluate(() => ({ hash: location.hash, k: localStorage.getItem(NS + "edu.kids"), moved: localStorage.getItem(NS + "edu.moved"), applied: moveApply(location.href) }));
    expect(mv.hash, `${g} 주소에 코드 남음`).not.toContain("move=");
    expect(mv.k, `${g} 옮기기 적용됨`).toBe(KIDS);
    expect(mv.moved, `${g} 옮김 표시`).toBeNull();
    expect(mv.applied, `${g} moveApply`).toBe(false);

    /* 앱처럼 쓰기 창: 옮기기 코드 칸 없음 */
    await page.evaluate(() => { try { openInstall(); } catch (e) {} }); await page.waitForTimeout(300);
    expect(await page.locator("body").innerText(), `${g} 설치 창 옮기기`).not.toContain("옮기기 코드");
    await page.evaluate(() => { try { closeInstall(); } catch (e) {} });

    /* 이용자가 직접 지우기: 한 번 누르면 안 지워지고, 두 번째에 지워짐 */
    await page.goto(`/${g}/#my`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
    await page.getByRole("button", { name: "이 휴대폰에서 지우기" }).click(); await page.waitForTimeout(200);
    expect(await page.evaluate(() => localStorage.getItem(NS + "edu.kids")), `${g} 한 번 눌러 지워짐`).toBe(KIDS);
    await page.getByRole("button", { name: "이 휴대폰에서 지우기" }).click(); await page.waitForTimeout(300);
    const after = await page.evaluate(() => ({ k: localStorage.getItem(NS + "edu.kids"), m: localStorage.getItem(NS + "edu.myEv") }));
    expect(after, `${g} 두 번째에 지워짐`).toEqual({ k: null, m: null });
    expect(await page.locator("#view").innerText(), `${g} 지운 뒤 안내`).not.toContain("예전에 이 휴대폰(이 인터넷 창)에 등록한");
  }
  const leak = sent.filter((u) => /가상아이별명|가상일정제목|옮긴가상|새가상|A123/.test(u));
  expect(leak, "바깥·통계 요청에 가상 아이 정보").toEqual([]);
});

for (const w of [180, 200, 240]) {
  test.describe(`폭 ${w}`, () => {
    test.use({ viewport: { width: w, height: w * 2 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true });
    test(`200 폭 ${w}: 마이·쉼 안내 가로 넘침 없음`, async ({ page }, info) => {
      test.skip(info.project.name !== "폰390", "한 번만");
      await page.route(/goatcounter|gc\.zgo|raw\.github|fonts\./, (r) => r.abort());
      const bad = {};
      for (const g of GU) {
        await page.goto(`/${g}/`); await page.waitForLoadState("networkidle");
        await page.evaluate((k) => { localStorage.setItem(NS + "edu.kids", k); localStorage.setItem(NS + "edu.installDone", "1"); }, KIDS);
        for (const h of ["#my", "#kid/new"]) {
          await page.goto(`/${g}/?t=w${h}`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(400);
          const o = await page.evaluate(() => document.scrollingElement.scrollWidth - document.documentElement.clientWidth);
          if (o > 2) bad[`${g}${h}`] = o;
        }
      }
      expect(bad, JSON.stringify(bad)).toEqual({});
    });
  });
}

/* 200d: 검색 결과에 보이는 설명(description)·앱 설명에 아직 열지 않은 메뉴(급식·병원·혜택 등)가 없어야 함 */
test("200 검색 설명에 비공개 메뉴 이름 없음 (입구·5개 구·앱 설명)", async ({ request }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  const bad = /혜택|도서관|유치원|행사/;   /* 235: 급식·병원은 12-14 정식 공개 */
  const pages = ["/entry/", ...GU.map((g) => `/${g}/`)];
  for (const u of pages) {
    const t = await (await request.get(u)).text();
    const d = (t.match(/<meta name="description" content="([^"]*)"/) || [])[1] || "";
    expect(d, `${u} description 있음`).not.toBe("");
    expect(d, `${u} description`).not.toMatch(bad);
    const og = (t.match(/<meta property="og:description" content="([^"]*)"/) || [])[1] || "";
    expect(og, `${u} og:description`).not.toMatch(bad);
  }
  for (const g of GU) {
    const r = await request.get(`/${g}/manifest.webmanifest`);
    if (r.ok()) expect(JSON.parse(await r.text()).description || "", `${g} 앱 설명`).not.toMatch(bad);
  }
});


/* 200f: 클로드 검수자 HYO-016 Q2·Q7 보완 — 지우기는 이 브라우저의 5개 구·옛 키 모두, 쉬는 동안 옛 키를 구 이름 아래로 복사하지 않음,
   실제와 같은 모양의 통계 스크립트(가짜 count.js)로 보낸 값에도 가상 아이 정보 0 */
test("200 지우기 범위: 5개 구·옛 키 모두 · 옛 키 복사 안 함 · 통계 값에 아이 정보 0", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  test.setTimeout(180000);
  await page.route(/gc\.zgo\.at\/count\.js/, (r) => r.fulfill({ status: 200, contentType: "text/javascript", body: require("./_gcfake").BODY }));
  await require("./_gcfake").collect(page);
  await page.route(/goatcounter\.com|raw\.github|fonts\./, (r) => r.abort());
  await page.goto(`/yuseong/`); await page.waitForLoadState("networkidle");
  /* 옛 키(구 구분 없음)와 다른 구 키를 심음 — 아직 옮긴 표시는 없는 상태로 */
  await page.evaluate((k) => { localStorage.clear(); localStorage.setItem("edu.kids", k); localStorage.setItem("edu.myEv", "[{\"id\":\"m\",\"title\":\"가상일정제목\"}]"); localStorage.setItem("edu.school", "7000000");
    localStorage.setItem("djseogu:edu.kids", k); localStorage.setItem("daedeok:edu.myEv", "[{\"id\":\"m2\",\"title\":\"가상일정제목\"}]"); localStorage.setItem("edu.region", "x"); }, KIDS);
  await page.goto(`/yuseong/?t=mig#home`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(500);
  const mig = await page.evaluate(() => ({ kids: localStorage.getItem("yuseong:edu.kids"), myev: localStorage.getItem("yuseong:edu.myEv"), sc: localStorage.getItem("yuseong:edu.school"), region: localStorage.getItem("yuseong:edu.region") }));
  expect(mig, "쉬는 동안 옛 아이 키는 복사 안 함(다른 값은 복사)").toEqual({ kids: null, myev: null, sc: null, region: "x" });
  for (const r of ["home", "my", "kid/new", "myev/new", "schools", "acas", "about", "privacy"]) { await page.goto(`/yuseong/?t=${r}#${r}`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300); }
  const gc = await page.evaluate(() => (window.__gc || []).map((o) => JSON.stringify(o)).join("\n"));
  expect(gc.length, "가짜 통계가 실제로 불림").toBeGreaterThan(0);
  expect(gc, "통계 값에 가상 아이 정보").not.toMatch(/가상아이별명|가상일정제목|A123|7000000/);
  await page.goto(`/yuseong/#my`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
  expect(await page.locator("#view").innerText()).toContain("대전 5개 구 모두 포함");
  if (KO.KID_OFF) {
    await page.getByRole("button", { name: "이 휴대폰에서 지우기" }).click(); await page.waitForTimeout(200);
    await page.getByRole("button", { name: "이 휴대폰에서 지우기" }).click(); await page.waitForTimeout(300);
  } else {   /* 208i: 켠 상태에서는 '아이 정보 모두 지우기'가 같은 범위(5개 구·옛 키)를 지움 */
    await page.locator(".kid-wipe").click(); await page.waitForTimeout(200);
    await page.locator(".kid-wipe").click(); await page.waitForTimeout(300);
  }
  const left = await page.evaluate(() => Object.keys(localStorage).filter((k) => /(^|:)edu\.(kids|myEv|school)$/.test(k)));
  expect(left, "남은 아이 정보 키").toEqual([]);
  expect(await page.evaluate(() => localStorage.getItem("edu.region")), "아이 정보가 아닌 값은 그대로").toBe("x");
});


/* 200h: 처리방침 운영 주체 표기 — 사업자등록 전 개인 운영(운영 주체 ≠ 운영 브랜드), 다른 사업 정보 없음, 빈칸은 '확인 필요' */
test("200 처리방침 운영 주체: 개인 운영(대표 성명 확인 칸)·보호책임자 본인·전용 메일 (5개 구, 208i-p)", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  await page.route(/goatcounter|gc\.zgo|raw\.github|fonts\./, (r) => r.abort());
  for (const g of GU) {
    await page.goto(`/${g}/?t=pp#privacy`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
    const t = await page.locator("#view").innerText();
    /* 208i-p(대표 결정 91cfd7, ac3605 대체): 개인 운영 — 대표 실제 성명. 반영 직전 대표가 넣으므로 지금은 노란 확인 칸, '곁나루'로 대신 표시하지 않음 */
    expect(t, `${g} 개인 운영 표기`).toContain("개인 이준식");   /* 219 확정 */
    expect(t, `${g} 설립 전 표시`).toContain("사업자등록·법인 설립 전");
    expect(t, `${g} 보호책임자 = 운영자 본인`).toContain("개인정보 보호책임자: 운영자 이준식 본인");
    expect(t, `${g} 연락처`).toContain("hyoforest.kr@gmail.com");
    expect(t, `${g} 설립 뒤 변경 안내`).toContain("바꾸기 전에 미리 알려 드려요");
    expect(t, `${g} 곁나루를 운영자로 대신 표시 안 함`).not.toMatch(/곁나루 개인정보 담당|사업자등록 준비 중인 운영 브랜드|〔전자우편 또는 전화〕/);
    expect(t, `${g} 분쟁조정 번호`).toContain("1833-6972");
    expect(t, `${g} 다른 사업 정보`).not.toMatch(/라그릴스|lagrills|용인|펜션|바베큐/i);
    expect(t, `${g} 법인처럼 보이는 표기`).not.toMatch(/\(주\)|주식회사|㈜/);
  }
});

/* 200h: 곁나루 설립 뒤 전환 미리 확인 — OPERATOR.stage 를 'business' 로 바꾸면 사업자 칸이 나타남(가상 값, 화면 안에서만) */
test("200 처리방침 설립 뒤 전환 모양(가상 값)", async ({ page }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  await page.route(/goatcounter|gc\.zgo|raw\.github|fonts\./, (r) => r.abort());
  await page.goto(`/yuseong/?t=pb#privacy`); await page.waitForLoadState("networkidle");
  await page.evaluate(() => { OPERATOR.stage = "business"; OPERATOR.biz.name = "가상상호"; OPERATOR.personName = "가상성명"; viewPrivacy(); });
  const t = await page.locator("#view").innerText();
  expect(t).toContain("가상상호(이하 '곁나루')");
  expect(t).toContain("〔사업자등록번호〕");
  expect(t).not.toContain("사업자등록·법인 설립 전이라 회사가 아니며");
});

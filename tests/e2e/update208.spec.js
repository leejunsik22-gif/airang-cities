/* 208h (피트 HYO-032 운영 전 필수): 지금 운영판(main 0e01527 — 아이 정보 입력 열림, 서비스워커 v18)을 쓰던 휴대폰이 오픈 후보(208g: 아이 정보 쉼·알레르기 끔·백업 축소)로 갱신될 때
   (update202 와 같은 절차, 옛 판만 지금 운영판으로 바꿈. 추가: 가상 알레르기 값 edu.al 도 요청에 0, 기기 값 보존, 새 판에서 알레르기 표시 0)
   ① 갱신 과정의 모든 요청(주소·머리글·본문, 서비스워커가 보낸 것 포함)에 가상 아이 정보 0
   ② 예전 앱 저장본(서비스워커 캐시 v18)이 지워지고, 인터넷이 끊겨도 새 판(아이 추가 없음)이 뜸
   ③ 예전 기기 저장 아이 정보는 지우지도 보내지도 않음(이용자가 직접 지울 때까지 그대로)
   가상 자료만 사용. 통계·글꼴·GitHub 원본 요청은 막고 기록만. 자체 서버(포트 8796)에서 옛 판/새 판을 바꿔 가며 띄움. */
const { test, expect } = require("@playwright/test");
const { execFileSync } = require("child_process");
const fs = require("fs");
const http = require("http");
const path = require("path");
const os = require("os");

const ROOT = path.join(__dirname, "..", "..");
const OLD_COMMIT = process.env.UPDATE208_OLD || "0e01527";   /* 지금 운영 main */
const PORT = 8797;
const FAKE = /가상아이별명|가상일정제목|A123|7000000|가상학원|\[3,9\]|edu\.al/;
const KIDS = JSON.stringify([{ id: "k1", name: "가상아이별명", code: "", grade: 2, gy: 2026, color: 0, al: [1], acas: [{ id: "A123", n: "가상학원" }] }]);
const MYEV = JSON.stringify([{ id: "m1", kid: "k1", title: "가상일정제목", start: "2026-12-20", end: "", rep: "none" }]);
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".json": "application/json", ".webmanifest": "application/manifest+json", ".png": "image/png", ".webp": "image/webp", ".svg": "image/svg+xml", ".css": "text/css", ".jpg": "image/jpeg" };

test("208h 지금 운영판(0e01527) → 오픈 후보 갱신: 요청·캐시에 아이·알레르기 정보 0, 옛 저장본 지움, 끊김에도 새 판, 기기 값 보존", async ({ browser }, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  test.setTimeout(240000);

  /* 옛 판·새 판 만들기(유성만) */
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "u208-"));
  const src = path.join(tmp, "src"); fs.mkdirSync(src);
  execFileSync("bash", ["-c", `git -C "${ROOT}" archive ${OLD_COMMIT} app | tar -x -C "${src}"`]);
  execFileSync("python3", [path.join(src, "app/build.py"), "--out", path.join(tmp, "old"), "--city", "yuseong"], { cwd: src, stdio: "ignore" });
  execFileSync("python3", [path.join(ROOT, "app/build.py"), "--out", path.join(tmp, "new"), "--city", "yuseong"], { cwd: ROOT, stdio: "ignore" });
  for (const v of ["old", "new"]) fs.cpSync(path.join(ROOT, "data", "yuseong"), path.join(tmp, v, "yuseong", "data"), { recursive: true });
  expect(fs.readFileSync(path.join(tmp, "old/yuseong/index.html"), "utf8")).not.toContain("const KID_OFF = true;");
  expect(fs.readFileSync(path.join(tmp, "new/yuseong/index.html"), "utf8")).toContain("const KID_OFF = false;");   /* 208i: 아이 정보 켬(4f4cc8) */

  /* 273: 새 판 저장본 이름을 고정값(v19) 대신 새로 만든 sw.js 에서 읽음 — 로고 변경으로 판이 v20 이 되어도 같은 시험 */
  const NEWC = (fs.readFileSync(path.join(tmp, "new/yuseong/sw.js"), "utf8").match(/const CACHE = "([^"]+)"/) || [])[1];
  expect(NEWC && NEWC !== "yuseong-app-v18", "새 판 저장본 이름").toBeTruthy();

  let side = "old";
  const server = http.createServer((q, s) => {
    let p = decodeURIComponent(new URL(q.url, "http://x").pathname);
    if (p.endsWith("/")) p += "index.html";
    const f = path.join(tmp, side, path.normalize(p));
    if (!f.startsWith(path.join(tmp, side)) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { s.writeHead(404); return s.end(); }
    s.writeHead(200, { "content-type": TYPES[path.extname(f)] || "application/octet-stream", "cache-control": "no-cache" });
    fs.createReadStream(f).pipe(s);
  });
  await new Promise((r) => server.listen(PORT, "127.0.0.1", r));
  const BASE = `http://127.0.0.1:${PORT}/yuseong/`;

  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, locale: "ko-KR", serviceWorkers: "allow" });
  const sent = [];
  await ctx.route(/gc\.zgo|goatcounter|raw\.github|fonts\./, (r) => r.abort());
  ctx.on("request", async (q) => {
    let h = ""; try { h = JSON.stringify(await q.allHeaders()); } catch (e) { h = JSON.stringify(q.headers()); }
    sent.push({ side, line: decodeURIComponent(q.url()) + " " + h + " " + (q.postData() || "") });
  });
  const page = await ctx.newPage();
  try {
    /* 1) 옛 판으로 열고, 예전에 쓰던 것처럼 아이 정보가 저장된 상태를 만듦(가상) + 서비스워커 저장본 생김 */
    await page.goto(BASE); await page.waitForLoadState("networkidle");
    await page.evaluate(([k, m]) => { localStorage.setItem("yuseong:edu.kids", k); localStorage.setItem("yuseong:edu.myEv", m); localStorage.setItem("yuseong:edu.school", "7000000"); localStorage.setItem("yuseong:edu.installDone", "1"); localStorage.setItem("yuseong:edu.al", "[3,9]"); }, [KIDS, MYEV]);
    await page.evaluate(() => navigator.serviceWorker.ready);
    await page.reload(); await page.waitForLoadState("networkidle");
    expect(await page.evaluate(() => caches.keys()), "옛 판 저장본").toContain("yuseong-app-v18");
    expect(await page.locator("#view").innerText(), "옛 판은 아이 이름이 보임(시험 준비 확인)").toContain("가상아이별명");

    /* 2) 서버를 새 판으로 바꾸고 다시 열기(실제 갱신과 같은 순서: 화면 새로 받기 → 서비스워커 새로 설치 → 옛 저장본 지움 → 화면 다시 그림) */
    side = "new";
    await page.reload(); await page.waitForLoadState("networkidle");
    /* 208h(제미나이 HYO-032 권고·피트 운영 전 필수): 서비스워커 새 판 설치를 명시적으로 기다림 — 갱신 확인을 직접 부르고, 새 저장본이 생길 때까지(최대 30초) 기다림. 못 기다리면 실패로 본다(예전엔 오류를 삼킴). */
    /* 앱이 새 서비스워커를 받으면 스스로 다시 열리므로(화면 이동), 확인은 이동이 끝날 때마다 다시 시도한다 */
    await page.evaluate(() => navigator.serviceWorker.getRegistration().then((r) => r && r.update())).catch(() => {});
    let swOk = false;
    for (let i = 0; i < 60 && !swOk; i++) {
      try { const k = await page.evaluate(() => caches.keys()); swOk = !k.includes("yuseong-app-v18") && k.includes(NEWC); } catch (e) { /* 이동 중 */ }
      if (!swOk) await page.waitForTimeout(500);
      if (!swOk && i % 10 === 9) {   /* 5초마다: 실제 이용자처럼 다시 열고 갱신 확인을 다시 부름 */
        await page.reload().catch(() => {}); await page.waitForLoadState("networkidle").catch(() => {});
        await page.evaluate(() => navigator.serviceWorker.getRegistration().then((r) => r && r.update())).catch(() => {});
      }
    }
    expect(swOk, "새 서비스워커 설치·옛 저장본 정리(30초 안)").toBe(true);
    await page.waitForTimeout(1500); await page.waitForLoadState("networkidle");
    const keys = await page.evaluate(() => caches.keys());
    expect(keys, "옛 저장본(v18) 지움").not.toContain("yuseong-app-v18");
    expect(keys, "새 저장본(" + NEWC + ")").toContain(NEWC);
    for (const h of ["#home", "#my", "#kid/k1", "#kid/new", "#myev/m1", "#about", "#privacy"]) {
      await page.goto(BASE + "?t=" + encodeURIComponent(h) + h); await page.waitForLoadState("networkidle"); await page.waitForTimeout(300);
      const t = await page.locator("#view").innerText();
      expect(t, `새 판 ${h} 아이 이름`).not.toContain("가상아이별명");
    }

    /* 3) 인터넷이 끊겨도 새 판이 뜸(옛 화면으로 돌아가지 않음) */
    await ctx.setOffline(true);
    await page.goto(BASE + "?t=off#home").catch(() => {}); await page.waitForTimeout(800);
    const html = await page.content();
    expect(html, "끊김 상태 새 판").toContain("const KID_OFF = false;");
    expect(html, "끊김 상태 새 판(기기 단위 알레르기 끔)").toContain("const AL_DEVICE_OFF = true;");
    expect(await page.locator("#view").innerText(), "끊김 상태 예전 아이 이름 안 보임").not.toContain("가상아이별명");
    await ctx.setOffline(false);

    /* 4) 기기 자료는 그대로(이용자가 직접 지울 때까지) */
    const kept = await page.evaluate(() => ({ k: localStorage.getItem("yuseong:edu.kids"), m: localStorage.getItem("yuseong:edu.myEv"), a: localStorage.getItem("yuseong:edu.al") }));
    expect(kept.k && kept.m, "예전 기기 자료 보존(지우지 않음)").toBeTruthy();
    expect(kept.k, "208i: 아이는 남고 이름은 기기에서 정리됨").not.toContain("가상아이별명");
    expect(kept.a, "기기 알레르기 값 보존(읽지도 지우지도 않음)").toBe("[3,9]");
    await page.goto(BASE + "?t=my#my"); await page.waitForLoadState("networkidle");
    expect(await page.locator("#view").innerText(), "새 판 마이 화면 알레르기 카드 없음").not.toContain("우리 아이 알레르기");

    /* 5) 갱신 뒤 모든 요청(주소·머리글·본문)에 가상 아이 정보 0 */
    const after = sent.filter((x) => x.side === "new");
    expect(after.length, "새 판 요청이 실제로 기록됨").toBeGreaterThan(5);
    expect(after.filter((x) => FAKE.test(x.line)).map((x) => x.line.slice(0, 200)), "갱신 뒤 요청에 가상 아이 정보").toEqual([]);
  } finally {
    await ctx.close(); server.close(); fs.rmSync(tmp, { recursive: true, force: true });
  }
});

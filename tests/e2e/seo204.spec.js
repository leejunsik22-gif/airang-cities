// 204: 검색 노출 기본값 — 검색 제목·대표 주소(canonical)·공유 주소(og:url)·공유 그림 전체 주소·구조화 데이터, 맨 위 robots.txt·sitemap.xml
// 화면(디자인)은 바꾸지 않음. 공개 전 메뉴 이름(급식·병원·혜택 등)이 검색 제목·설명에 없어야 함(200d 규칙 유지)
const { test, expect } = require("@playwright/test");
const { execFileSync } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path");
const GU = ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"];
const BAD = /소아과|혜택|도서관|유치원|행사/;   /* 235: 급식·병원은 12-14 정식 공개 — 검색 문구에 허용 */
const pick = (t, re) => (t.match(re) || [])[1] || "";

for (const u of ["/entry/", ...GU.map((g) => `/${g}/`)]) {
  test(`204 검색 기본값 ${u}`, async ({ request }, info) => {
    test.skip(info.project.name !== "폰390", "한 번만");
    const t = await (await request.get(u)).text();
    const title = pick(t, /<title>([^<]*)<\/title>/);
    expect(title).toMatch(/^효숲 .+ \| .*학교 일정·급식·학원·병원 정보$/   /* 235 */);
    expect(title).not.toMatch(BAD);
    expect(pick(t, /<meta name="description" content="([^"]*)"/)).not.toMatch(BAD);
    expect(pick(t, /<link rel="canonical" href="([^"]*)"/)).toBe(`https://hyoforest.com${u}`);
    expect(pick(t, /<meta property="og:url" content="([^"]*)"/)).toBe(`https://hyoforest.com${u}`);
    expect(pick(t, /<meta property="og:image" content="([^"]*)"/)).toMatch(/^https:\/\/hyoforest\.com\//);
    expect((t.match(/rel="canonical"/g) || []).length, "대표 주소 1개").toBe(1);
    for (const m of t.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)) JSON.parse(m[1]);   /* 깨진 구조화 데이터 없음 */
    if (u === "/entry/") expect(t).toContain('"@type": "WebSite"');
  });
}

test("204 맨 위 robots.txt·sitemap.xml·검색용 페이지 경로 표시", async ({}, info) => {
  test.skip(info.project.name !== "폰390", "한 번만");
  const out = fs.mkdtempSync(path.join(os.tmpdir(), "seo204-"));
  execFileSync("python3", ["app/build.py", "--out", out], { stdio: "ignore" });
  execFileSync("python3", ["app/seo.py", "--out", out, "--data", "data"], { stdio: "ignore" });
  const robots = fs.readFileSync(path.join(out, "robots.txt"), "utf8");
  expect(robots).toContain("Sitemap: https://hyoforest.com/sitemap.xml");
  expect(robots).not.toMatch(/Disallow: \/\s*$/m);   /* 사이트 전체를 막지 않음 */
  for (const g of GU) expect(robots).not.toContain(`Disallow: /${g}`);
  const sm = fs.readFileSync(path.join(out, "sitemap.xml"), "utf8");
  for (const g of [...GU, "entry"]) expect(sm).toContain(`<loc>https://hyoforest.com/${g}/sitemap.xml</loc>`);
  const all = GU.map((g) => fs.readFileSync(path.join(out, g, "sitemap.xml"), "utf8")).join("");
  expect(all).not.toMatch(/guide\/(kinder|library|events)/);   /* 공개 전 메뉴 안내 페이지는 사이트맵에 없음 */
  /* 244: 병원(소아과 안내)은 12-15 정식 오픈 때 공개 — 병원 자료가 공개(검문 통과)된 구에서만 사이트맵에 있어야 함 */
  for (const gu of GU) {
    const st = JSON.parse(fs.readFileSync(path.join("data", gu, "_status.json"), "utf8"));
    const open = !!(st.files && st.files["hospitals.json"] && st.files["hospitals.json"].published) && fs.existsSync(path.join("data", gu, "hospitals.json"));
    const smg = fs.readFileSync(path.join(out, gu, "sitemap.xml"), "utf8");
    if (!open) expect(smg, `${gu} 병원 미공개`).not.toMatch(/guide\/pediatrics/);
  }
  const g = fs.readFileSync(path.join(out, "yuseong", "guide", "academy", "math.html"), "utf8");
  const ld = JSON.parse(pick(g, /<script type="application\/ld\+json">([\s\S]*?)<\/script>/));
  expect(ld["@type"]).toBe("BreadcrumbList");
  for (const it of ld.itemListElement.filter((x) => x.item)) expect(it.item).toMatch(/^https:\/\/hyoforest\.com\/yuseong\/guide\/[^.]*$/);
  fs.rmSync(out, { recursive: true, force: true });
});

// 226: 새 문의 알림 — 고정 문구·개인정보 0·시간당 한도·실패해도 접수 성공·바인딩 없으면 꺼짐. 가상 자료만. 실행: node tests/unit/notify226.mjs
import { onRequestPost as inquiryPost } from "../../functions/api/inquiry/index.js";
import { notifyNewInquiry, buildMime, NOTIFY } from "../../functions/_shared/notify.js";
let fail = 0; const ok = (c, m) => { console.log((c ? "통과 " : "실패 ") + m); if (!c) fail++; };

/* 가상 D1: 문의·도배방지·알림 표만 흉내 */
function mkDB() {
  const t = { inquiries: [], rate: [], notify: [] };
  return { t, prepare(sql) { let args = []; const st = {
    bind(...a) { args = a; return st; },
    async run() {
      if (/INSERT INTO inquiries/.test(sql)) { t.inquiries.push(args); return { meta: { last_row_id: t.inquiries.length } }; }
      if (/INSERT INTO inquiry_rate/.test(sql)) t.rate.push(args[1]);
      if (/INSERT INTO inquiry_notify/.test(sql)) t.notify.push(args[0]);
      if (/UPDATE inquiry_notify/.test(sql)) (t.st = t.st || {})[args[1]] = args[0];
      if (/DELETE FROM inquiry_notify/.test(sql)) t.notify = t.notify.filter((x) => x >= args[0]);
      return { meta: {} };
    },
    async first() {
      if (/FROM inquiry_notify/.test(sql)) return { n: t.notify.filter((x) => x > args[0]).length };
      return { n: 0 };
    } }; return st; } };
}
class FakeEM { constructor(f, to, raw) { this.from = f; this.to = to; this.raw = raw; } }
const mkSender = (fail = false) => { const sent = []; return { sent, async send(m) { if (fail) throw new Error("가상 실패"); sent.push(m); } }; };
const SECRET_BODY = "가상문의본문-아이이름-가나다";
const mkReq = (body) => ({ headers: { get: (k) => ({ "cf-connecting-ip": "203.0.113.9", origin: "https://example.test", host: "example.test", "content-length": "80" })[k] || null }, url: "https://example.test/api/inquiry", text: async () => JSON.stringify(body) });
const envBase = { HASH_SALT: "가상-솔트-0123456789abc" };

/* 1) 바인딩 없음 → 알림 꺼짐, 접수는 성공 */
{ const db = mkDB(); const r = await inquiryPost({ request: mkReq({ kind: "use", body: SECRET_BODY, gu: "서구" }), env: { ...envBase, INQ_DB: db } });
  ok(r.status === 200 && db.t.inquiries.length === 1 && db.t.notify.length === 0, "바인딩 없음: 접수 성공·알림 기록 0(기본 꺼짐)"); }

/* 2) 바인딩 있음 → 1통, 고정 문구, 개인정보 0 */
{ const db = mkDB(), s = mkSender(); const env = { ...envBase, INQ_DB: db, INQ_NOTIFY: s };
  const res = await notifyNewInquiry(env, db, Date.now(), { EmailMessage: FakeEM });
  const raw = s.sent[0] && s.sent[0].raw || "";
  const dec = raw.split("\r\n\r\n")[1] ? new TextDecoder().decode(Uint8Array.from(atob(raw.split("\r\n\r\n")[1]), c => c.charCodeAt(0))) : "";
  ok(res === "sent" && s.sent.length === 1 && s.sent[0].to === NOTIFY.to && s.sent[0].from === NOTIFY.from, "바인딩 있음: 운영자 메일로 1통");
  ok(dec === NOTIFY.text.replace(/\r\n/g, "\r\n") && /admin\.hyoforest\.com\/$/m.test(dec.split("\r\n")[1]), "본문 = 고정 문구(관리자 고정 주소만)");
  ok(!/서구|use|이용|가상문의|ticket|id=|203\.0\.113/.test(raw + dec), "개인정보·종류·구·접수 번호·접속 값 0"); }

/* 3) 처리기 경유: 본문은 메일에 안 들어감 + 접수 성공 */
{ const db = mkDB(), s = mkSender(); const env = { ...envBase, INQ_DB: db, INQ_NOTIFY: s };
  /* 처리기는 cloudflare:email 을 불러오므로 node 에서는 'error' 로 끝남 → 그래도 접수 성공이어야 함 */
  const r = await inquiryPost({ request: mkReq({ kind: "use", body: SECRET_BODY, gu: "서구" }), env, waitUntil: () => {} });
  ok(r.status === 200 && db.t.inquiries.length === 1, "알림 모듈 오류여도 접수 성공(200)"); }

/* 4) 보내기 실패 → 'error', 예외 밖으로 안 나감 */
{ const db = mkDB(), s = mkSender(true); const res = await notifyNewInquiry({ INQ_NOTIFY: s }, db, Date.now(), { EmailMessage: FakeEM });
  ok(res === "error", "보내기 실패 → 오류 표시만, 예외 없음"); }

/* 5) 시간당 한도: 10건 접수 → 6통, 1시간 지나면 다시 */
{ const db = mkDB(), s = mkSender(); const env = { INQ_NOTIFY: s }; const t0 = Date.now(); const out = [];
  for (let i = 0; i < 10; i++) out.push(await notifyNewInquiry(env, db, t0 + i * 1000, { EmailMessage: FakeEM }));
  ok(s.sent.length === NOTIFY.perHour && out.filter((x) => x === "limited").length === 10 - NOTIFY.perHour, `한 시간 10건 → ${NOTIFY.perHour}통만, 나머지 '한도'`);
  const later = await notifyNewInquiry(env, db, t0 + 3600000 + 20000, { EmailMessage: FakeEM });
  ok(later === "sent", "한 시간 지난 뒤 다시 보냄"); }

/* 5b) 결과 기록(개인정보 없이 시각·결과만) */
{ const db = mkDB(), s1 = mkSender(), s2 = mkSender(true); const t0 = Date.now();
  await notifyNewInquiry({ INQ_NOTIFY: s1 }, db, t0, { EmailMessage: FakeEM }); await notifyNewInquiry({ INQ_NOTIFY: s2 }, db, t0 + 1, { EmailMessage: FakeEM });
  ok(db.t.st && db.t.st[t0] === "sent" && db.t.st[t0 + 1] === "error", "결과 기록: 보냄·실패를 시각별로 남김(관리자 확인용)"); }

/* 6) 끄기 스위치 */
{ const db = mkDB(), s = mkSender(); ok((await notifyNewInquiry({ INQ_NOTIFY: s, INQ_NOTIFY_OFF: "1" }, db, Date.now(), { EmailMessage: FakeEM })) === "off" && s.sent.length === 0, "INQ_NOTIFY_OFF=1 → 보내지 않음"); }

/* 7) MIME 형식 */
{ const m = buildMime(Date.UTC(2026, 11, 14, 6, 0)); ok(/^From: =\?UTF-8\?B\?.+\?= <noreply@hyoforest\.com>\r\nTo: hyoforest\.kr@gmail\.com\r\nSubject: =\?UTF-8\?B\?/.test(m) && /Content-Type: text\/plain; charset=UTF-8/.test(m), "메일 머리글 형식(받는 사람 하나 고정)"); }

console.log(fail ? `실패 ${fail}건` : "전체 통과"); process.exit(fail ? 1 : 0);

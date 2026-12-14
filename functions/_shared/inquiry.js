// 아이랑 문의 접수 — 공통 부품 v01후보 (2026-11-09, A안: Cloudflare Pages Functions + D1)
// 원본 참고: 피트 airang-inquiry-v01 (Flask) — 유형·상태·검증·보안 머리말 구조를 옮기고, 058 재시험에서 나온 문제를 보완.
// 이 파일은 경로(route)를 만들지 않는다(onRequest 없음). 운영 연결 전 시험용.

export const TYPES = { use: "이용 문의", fix: "정보 수정·오류 신고", ad: "광고·제휴 문의" };
export const STATES = ["새 문의", "처리 중", "완료"];
export const LIMITS = {
  body: 2000,             // 글자 수(한글도 2000자 — 058: 바이트 제한으로 1,810자에서 끊기던 문제 해결)
  reply: 254,
  perIp10m: 5,            // 같은 기기(주소)에서 10분에 5건
  perIpDay: 20,           // 하루 20건
  globalDay: 300,         // 전체 하루 300건(도배 방어)
  maxKeepDays: 180,       /* 151 대표 결정(11-22): 모든 문의는 처리 여부와 상관없이 접수 180일 뒤 삭제(옛 '완료 90일' 규칙 없앰) */
  warnDays: 30,           // 삭제 30일 전부터 접수함에 '곧 삭제' 표시
};
const DAY = 86400000;

export function json(data, status = 200, extra = {}) {
  return new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json; charset=utf-8", ...SEC, ...extra } });
}
export const SEC = { "cache-control": "no-store", "x-content-type-options": "nosniff", "referrer-policy": "no-referrer" };

export async function schema(db) {
  await db.prepare(`CREATE TABLE IF NOT EXISTS inquiries (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, body TEXT NOT NULL, reply TEXT NOT NULL DEFAULT '',
    gu TEXT NOT NULL DEFAULT '', screen TEXT NOT NULL DEFAULT '', state TEXT NOT NULL DEFAULT '새 문의',
    created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL, done_at INTEGER)`).run();
  await db.prepare(`CREATE TABLE IF NOT EXISTS inquiry_rate (ip_hash TEXT NOT NULL, at INTEGER NOT NULL)`).run();
  await db.prepare(`CREATE INDEX IF NOT EXISTS inquiry_rate_ip ON inquiry_rate(ip_hash, at)`).run();
}

// 보관 기간 지난 문의·접수 기록 지우기(관리자 화면 열 때마다 + 접수 때 실행 → 따로 예약 작업 불필요)
export async function purge(db, now = Date.now()) {
  await db.prepare(`DELETE FROM inquiries WHERE created_at < ?`).bind(now - LIMITS.maxKeepDays * DAY).run();
  await db.prepare(`DELETE FROM inquiry_rate WHERE at < ?`).bind(now - DAY).run();
}

/* 132·140: 회신 이메일을 받지 않으므로 이메일 형식 검사(EMAIL)는 지웠다. */
const RRN = /(?<!\d)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\s*-?\s*[1-8]\d{6}(?!\d)/;   /* 주민등록번호 형태. 143: 앞뒤가 숫자면 제외. 144: 앞 6자리가 날짜(월 01~12·일 01~31)일 때만 */
const SEP = "[\\s./-]{0,3}";   /* 144: 숫자 묶음 사이 구분(빈칸·점·빗금·줄표) 최대 3글자 */
const PHONE = new RegExp(`(?:\\+\\s?82|(?<![\\d.])00\\s?82|(?<![\\d.])82|(?<![\\d.])\\(?0)(?:[\\s.)/-]*\\(?0?\\)?[\\s./-]*)?1[016789]\\)?${SEP}\\d{3,4}${SEP}\\d{4}(?!\\d)`);   /* 휴대전화. 142: +82. 143: 82·(010)·숫자 경계. 144: 0082·빗금·구분 앞뒤 빈칸 */
const MAILBODY = /[\p{L}\p{N}._%+-]{1,64}\s?(?:@|[(\[]at[)\]])\s?[\p{L}\p{N}-]{1,63}(?:(?:\.|[(\[]dot[)\]])[\p{L}\p{N}-]{1,63}){0,4}(?:\.|[(\[]dot[)\]])\p{L}{2,24}/u;   /* 글 속 이메일. 143: 한글 주소·@ 앞뒤 빈칸·(at). 144: (dot)·[dot], 길이 제한(긴 글에서 검사가 느려지지 않게) */
/* 143: 검사할 때만 전각 글자(０１０·＠)를 보통 글자로, 여러 줄표(–—−)를 '-'로 바꿔 본다. 144: 보이지 않는 글자(폭 없는 빈칸) 빼고 본다. 저장되는 글은 그대로 */
const forCheck = (t) => t.normalize("NFKC").replace(/[\u200b-\u200d\u2060\ufeff]/g, "").replace(/[\u2010-\u2015\u2212\u30FC\uFF0D]/g, "-");

// 입력 검사 → { ok, value } 또는 { ok:false, field, msg }
export function validate(input) {
  const kindKey = String(input.kind || "");
  if (!TYPES[kindKey]) return { ok: false, field: "kind", msg: "문의 유형을 골라 주세요." };
  const body = String(input.body || "").replace(/\r\n/g, "\n").trim();
  if (!body) return { ok: false, field: "body", msg: "문의 내용을 적어 주세요." };
  if ([...body].length > LIMITS.body) return { ok: false, field: "body", msg: `문의 내용은 ${LIMITS.body}자까지 쓸 수 있어요.` };
  const chk = forCheck(body);
  if (RRN.test(chk)) return { ok: false, field: "body", msg: "주민등록번호처럼 보이는 숫자가 있어요. 지우고 보내 주세요." };
  if (PHONE.test(chk)) return { ok: false, field: "body", msg: "전화번호는 지워 주세요. 효숲은 이름·전화번호·이메일 같은 개인정보를 받지 않아요." };   /* 132: 제휴 문의도 예외 없음 */
  if (MAILBODY.test(chk)) return { ok: false, field: "body", msg: "이메일 주소는 지워 주세요. 효숲은 이름·전화번호·이메일 같은 개인정보를 받지 않아요." };   /* 142 */
  const clip = (s, n) => String(s || "").replace(/[\u0000-\u001f]/g, " ").trim().slice(0, n);
  /* 132: 개인정보 최소화 — 회신 이메일은 받지 않는다. 예전 화면·직접 요청으로 와도 저장하지 않고 빈 값으로. (DB 칸은 기존 자료 보존 위해 그대로) */
  return { ok: true, value: { kind: TYPES[kindKey], body, reply: "", gu: clip(input.gu, 20), screen: clip(input.screen, 40) } };
}

/* 202: HASH_SALT 가 빠졌을 때 공개된 고정값("dev-only")을 쓰면 저장된 값에서 접속 주소(IP)를 거꾸로 맞혀 볼 수 있었다.
   202b(피트 HYO-019 Q2): 운영판은 HASH_SALT(16자 이상) 등록이 필수 — 없으면 문의 접수·관리자 로그인을 안전하게 닫는다(503).
   시험판만 ALLOW_RANDOM_SALT="1" 일 때 서버가 켜질 때 만드는 무작위 값(저장·출력 안 함)을 쓴다. 효숲 정보 열람 화면은 이 값과 상관없이 그대로 열린다. */
/* 219a: Cloudflare 는 서버가 켜질 때(전역 범위) 무작위 값 만들기를 막아 배포가 거절됐다 → 처음 쓸 때 한 번만 만든다(뜻은 같음: 서버마다 한 번, 저장·출력 안 함) */
let FALLBACK_SALT = "";
function fallbackSalt() { if (!FALLBACK_SALT) FALLBACK_SALT = [...crypto.getRandomValues(new Uint8Array(32))].map((b) => b.toString(16).padStart(2, "0")).join(""); return FALLBACK_SALT; }
export function saltReady(env) { return typeof (env && env.HASH_SALT) === "string" && env.HASH_SALT.trim().length >= 16; }
export function saltUsable(env) { return saltReady(env) || (env && env.ALLOW_RANDOM_SALT === "1"); }
export const SALT_MISSING_USER_MSG = "지금은 문의를 받을 수 없어요. 잠시 뒤 다시 시도해 주세요.";
export const SALT_MISSING_ADMIN_MSG = "보안 비밀값(HASH_SALT)이 등록되지 않아 문의 접수와 관리자 로그인을 닫아 두었어요. Cloudflare 비밀 값에 16자 이상으로 등록해 주세요.";
export async function ipHash(request, env) {
  if (!saltUsable(env)) throw new Error("HASH_SALT 미등록");   /* 호출하는 쪽에서 먼저 saltUsable 로 막는다 — 여기 오면 코드 잘못 */
  const ip = request.headers.get("cf-connecting-ip") || "local";
  const day = new Date().toISOString().slice(0, 10);          // 날마다 바뀌는 값을 섞어 하루 넘게 추적 불가
  const salt = saltReady(env) ? env.HASH_SALT.trim() : fallbackSalt();
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`${salt}|${day}|${ip}`));
  return [...new Uint8Array(buf)].slice(0, 16).map((b) => b.toString(16).padStart(2, "0")).join("");
}

// ── 관리자 확인 v02 (2026-11-09 대표 결정: 카드 등록 없는 무료 방식) ──
// 대표만 아는 비밀번호(ADMIN_PASSWORD, Cloudflare 화면의 '비밀(Secret)'로 대표가 직접 등록 — 코드·GitHub에 없음)
// 로그인하면 12시간짜리 서명 쿠키를 줌. 비밀번호를 바꾸면 기존 로그인은 모두 풀림.
// 비밀번호가 없거나 12자 미만이면 관리자 기능은 닫힘(503) — 실수로 열린 채 공개되지 않게.
export const SESSION_HOURS = 12;
export const LOGIN_LIMIT = { perIp15m: 5, global1h: 30 };     // 틀린 비밀번호: 같은 기기 15분 5번, 전체 1시간 30번까지
const enc = new TextEncoder();
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
async function hmac(keyText, msg) {
  const key = await crypto.subtle.importKey("raw", enc.encode(keyText), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", key, enc.encode(msg)));
}
// 2026-11-09 대표 실사용 중 발견: 메모장에서 복사할 때 앞뒤 빈칸이 붙어 로그인이 안 됨 → 저장값·입력값 모두 앞뒤 빈칸 무시
const pw = (env) => (typeof env.ADMIN_PASSWORD === "string" ? env.ADMIN_PASSWORD.trim() : "");
export function passwordReady(env) { return [...pw(env)].length >= 12; }
/* 150: 비밀번호가 비었는지·짧은지(12자 미만) 구분해 알려 줌 — 11-21 재등록 때 "설정 안 됨"만 보여 원인을 헷갈렸던 일 */
export function passwordProblemMsg(env) { return pw(env) ? "관리자 비밀번호가 너무 짧아요. 12자 이상으로 다시 등록해 주세요." : "관리자 비밀번호가 아직 설정되지 않았어요."; }
// 같은 길이 비교(글자마다 시간 차이로 비밀번호를 알아내는 방법 차단): 둘 다 서명값으로 바꿔 비교
export async function passwordMatches(env, given) {
  const a = await hmac("pw-check", String(given || "").trim()), b = await hmac("pw-check", pw(env));
  let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}
export async function sessionCookie(env, request) {
  const exp = Date.now() + SESSION_HOURS * 3600000;
  const v = `${exp}.${await hmac("session|" + pw(env), String(exp))}`;
  const secure = new URL(request.url).protocol === "https:" ? "; Secure" : "";
  return `airang_admin=${v}; Path=/; HttpOnly; SameSite=Strict; Max-Age=${SESSION_HOURS * 3600}${secure}`;
}
export function clearCookie(request) {
  const secure = new URL(request.url).protocol === "https:" ? "; Secure" : "";
  return `airang_admin=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0${secure}`;
}
export async function adminUser(request, env) {
  if (!passwordReady(env)) return { status: 503, msg: passwordProblemMsg(env) };
  const m = (request.headers.get("cookie") || "").match(/(?:^|;\s*)airang_admin=(\d+)\.([0-9a-f]{64})(?:;|$)/);
  if (!m || +m[1] < Date.now()) return { status: 401, msg: "관리자 로그인이 필요해요." };
  if ((await hmac("session|" + pw(env), m[1])) !== m[2]) return { status: 401, msg: "관리자 로그인이 필요해요." };
  return { status: 200 };
}

// 다른 사이트에서 몰래 보낸 요청 차단(쿠키 로그인이라 필요)
export function sameOrigin(request) {
  const o = request.headers.get("origin");
  return !!o && o === new URL(request.url).origin;
}

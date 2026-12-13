// 202·202b: HASH_SALT 누락·짧음일 때 — 운영판은 문의 접수·관리자 로그인을 닫고(503), 시험판(ALLOW_RANDOM_SALT=1)만 무작위 대체.
// 공개 고정값("dev-only")은 어떤 경우에도 쓰지 않음. 가상 IP·가상 비밀값만 사용. 실행: node tests/unit/salt202.mjs
import { ipHash, saltReady, saltUsable } from "../../functions/_shared/inquiry.js";
import { onRequestPost as inquiryPost } from "../../functions/api/inquiry/index.js";
import { onRequestPost as loginPost } from "../../functions/api/inquiry/login.js";
import { createHash } from "node:crypto";

const IP = "203.0.113.7";   // 문서용 예시 IP
const req = { headers: { get: (k) => (k === "cf-connecting-ip" ? IP : null) } };
const day = new Date().toISOString().slice(0, 10);
const known = createHash("sha256").update(`dev-only|${day}|${IP}`).digest().subarray(0, 16).toString("hex");
let fail = 0; const ok = (c, m) => { console.log((c ? "통과 " : "실패 ") + m); if (!c) fail++; };

/* 1) 판정 */
ok(!saltReady({}) && !saltReady({ HASH_SALT: "short" }) && saltReady({ HASH_SALT: "x".repeat(16) }), "saltReady: 없음·16자 미만은 준비 안 됨");
ok(!saltUsable({}) && !saltUsable({ HASH_SALT: "short" }) && saltUsable({ ALLOW_RANDOM_SALT: "1" }), "saltUsable: 운영판은 등록 필수, 시험판 표시만 무작위 허용");

/* 2) 운영판(표시 없음) — ipHash 를 부르면 오류(공개값으로 조용히 계산하지 않음) */
let threw = false; try { await ipHash(req, {}); } catch (e) { threw = true; }
ok(threw, "운영판 비밀값 없음 → ipHash 계산 거부");

/* 3) 시험판 — 무작위 대체, 공개값 결과와 다름 */
const a = await ipHash(req, { ALLOW_RANDOM_SALT: "1" }), b = await ipHash(req, { ALLOW_RANDOM_SALT: "1", HASH_SALT: "short" });
ok(a !== known && a === b, "시험판 → 공개 고정값 결과와 다른 무작위 값(16자 미만은 없는 것으로 봄)");

/* 4) 등록값 사용 */
const s1 = await ipHash(req, { HASH_SALT: "가상-솔트-0123456789" }), s2 = await ipHash(req, { HASH_SALT: " 가상-솔트-0123456789 " });
ok(s1 === s2 && s1 !== a && s1 !== known && /^[0-9a-f]{32}$/.test(s1), "등록값 사용(앞뒤 빈칸 무시)·형식 32자");

/* 5) 처리기: 운영판 비밀값 없음 → 문의 접수·관리자 로그인 503, DB 는 건드리지 않음 */
let dbTouched = 0;
const DB = { prepare() { dbTouched++; return { bind() { return this; }, run: async () => ({}), first: async () => ({ n: 0 }) }; } };
const mkReq = (body) => ({ headers: { get: (k) => ({ "cf-connecting-ip": IP, origin: "https://example.test", host: "example.test", "content-length": "50" })[k] || null }, url: "https://example.test/api/inquiry", text: async () => JSON.stringify(body) });
const env0 = { INQ_DB: DB, ADMIN_PASSWORD: "가상-관리자-비밀번호-0001" };
const r1 = await inquiryPost({ request: mkReq({ kind: "use", body: "가상 문의 내용입니다." }), env: env0 });
const j1 = await r1.json();
ok(r1.status === 503 && !/HASH_SALT/.test(j1.msg), "문의 접수 닫힘(503), 이용자 안내에는 설정 이름을 드러내지 않음");
const r2 = await loginPost({ request: mkReq({ password: "가상-관리자-비밀번호-0001" }), env: env0 });
const j2 = await r2.json();
ok(r2.status === 503 && /HASH_SALT/.test(j2.msg), "관리자 로그인 닫힘(503) + 관리자 경고 문구");
ok(dbTouched === 0, "닫힐 때 DB 기록 0건(도배 방지·로그인 실패 표에 값 안 남김)");

process.exit(fail ? 1 : 0);

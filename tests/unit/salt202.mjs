// 202: HASH_SALT 누락·짧음일 때 공개 고정값을 쓰지 않는지 확인 (가상 IP만 사용)
import { ipHash, saltReady } from "../../functions/_shared/inquiry.js";
import { createHash } from "node:crypto";
const req = { headers: { get: (k) => (k === "cf-connecting-ip" ? "203.0.113.7" : null) } };   // 문서용 예시 IP
const day = new Date().toISOString().slice(0, 10);
const known = createHash("sha256").update(`dev-only|${day}|203.0.113.7`).digest().subarray(0, 16).toString("hex");
let fail = 0; const ok = (c, m) => { console.log((c ? "통과 " : "실패 ") + m); if (!c) fail++; };
const a = await ipHash(req, {}), b = await ipHash(req, { HASH_SALT: "short" });
ok(a !== known, "HASH_SALT 없음 → 공개 고정값(dev-only) 결과와 다름");
ok(b !== known && a === b, "16자 미만 → 없는 것으로 보고 같은 무작위 값 사용");
ok(!saltReady({}) && !saltReady({ HASH_SALT: "short" }) && saltReady({ HASH_SALT: "x".repeat(16) }), "saltReady 판정");
const s1 = await ipHash(req, { HASH_SALT: "가상-솔트-0123456789" }), s2 = await ipHash(req, { HASH_SALT: " 가상-솔트-0123456789 " });
ok(s1 === s2 && s1 !== a, "등록된 값 사용(앞뒤 빈칸 무시)");
ok(/^[0-9a-f]{32}$/.test(a), "결과 형식 32자");
process.exit(fail ? 1 : 0);

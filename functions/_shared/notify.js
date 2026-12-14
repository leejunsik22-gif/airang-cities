/* 226 (HYO-036 3AI 보완 반영, 2026-12-14): 새 문의 알림 — 운영자 메일(hyoforest.kr@gmail.com)로 고정 문구 1통.
   - 개인정보 0: 문의 본문·종류·구·화면·접수 번호·접속 값을 넣지 않는다(피트 Q1·제미나이 Q1). 관리자 주소는 고정 로그인 주소만.
   - 알림이 실패해도 문의 접수는 그대로(호출하는 쪽이 결과를 기다리지 않음).
   - 시간당 최대 NOTIFY.perHour 통. D1 에 먼저 기록하고 센 뒤 보내므로 서버가 여러 개여도 한도를 넘지 않는다(피트 P5).
   - 보내는 장치: Cloudflare Email Routing 의 send_email 바인딩(env.INQ_NOTIFY). 바인딩이 없으면 아무것도 하지 않음(기본 꺼짐).
     켜기(바인딩·Email Routing)는 대표 승인 뒤 운영 설정에서만. */
export const NOTIFY = {
  perHour: 6,
  from: "noreply@hyoforest.com",
  to: "hyoforest.kr@gmail.com",
  subject: "[효숲] 새로운 문의가 접수되었습니다",
  text: "새로운 문의가 접수되었습니다.\r\n관리자 화면에서 확인해 주세요: https://admin.hyoforest.com/\r\n\r\n효숲 문의 접수 알림 (자동 발송 · 이 메일에는 답장하지 마세요)",
};

const b64 = (s) => btoa(String.fromCharCode(...new TextEncoder().encode(s)));
export function buildMime(now) {
  const d = new Date(now).toUTCString().replace("GMT", "+0000");
  return [
    `From: =?UTF-8?B?${b64("효숲 알림")}?= <${NOTIFY.from}>`,
    `To: ${NOTIFY.to}`,
    `Subject: =?UTF-8?B?${b64(NOTIFY.subject)}?=`,
    `Date: ${d}`,
    `Message-ID: <inq-${now}-${Math.floor(Math.random() * 1e9)}@hyoforest.com>`,
    "MIME-Version: 1.0",
    "Content-Type: text/plain; charset=UTF-8",
    "Content-Transfer-Encoding: base64",
    "",
    b64(NOTIFY.text),
  ].join("\r\n");
}

/* 반환: "off" | "limited" | "sent" | "error" — 시험·기록용. 예외를 밖으로 던지지 않는다. */
export async function notifyNewInquiry(env, db, now, deps = {}) {
  try {
    const sender = env && env.INQ_NOTIFY;
    if (!sender || typeof sender.send !== "function" || env.INQ_NOTIFY_OFF === "1") return "off";
    /* 226b(피트 HYO-037): 결과(st)를 남겨 관리자가 알림 실패·한도를 셀 수 있게 — 개인정보 없음(시각·결과 글자만).
       한도는 일부러 "시도" 기준(실패·한도 건 포함)으로 센다: 도배·비용 방지 우선. 하루 지난 기록은 다음 알림 때 지움(정확히 24시간 뒤가 아닐 수 있음). */
    await db.prepare("CREATE TABLE IF NOT EXISTS inquiry_notify (at INTEGER NOT NULL, st TEXT NOT NULL DEFAULT 'try')").run();
    await db.prepare("INSERT INTO inquiry_notify (at, st) VALUES (?, 'try')").bind(now).run();
    const n = (await db.prepare("SELECT COUNT(*) AS n FROM inquiry_notify WHERE at>?").bind(now - 3600000).first()).n;
    await db.prepare("DELETE FROM inquiry_notify WHERE at<?").bind(now - 86400000).run();
    const mark = (st) => db.prepare("UPDATE inquiry_notify SET st=? WHERE at=? AND st='try'").bind(st, now).run().catch(() => {});
    if (n > NOTIFY.perHour) { await mark("limited"); return "limited"; }
    const EmailMessage = deps.EmailMessage || (await import("cloudflare:email")).EmailMessage;
    try { await sender.send(new EmailMessage(NOTIFY.from, NOTIFY.to, buildMime(now))); }
    catch (e) { await mark("error"); return "error"; }
    await mark("sent");
    return "sent";
  } catch (e) {
    return "error";
  }
}

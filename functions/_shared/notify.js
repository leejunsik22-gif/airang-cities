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
    await db.prepare("CREATE TABLE IF NOT EXISTS inquiry_notify (at INTEGER NOT NULL)").run();
    await db.prepare("INSERT INTO inquiry_notify (at) VALUES (?)").bind(now).run();
    const n = (await db.prepare("SELECT COUNT(*) AS n FROM inquiry_notify WHERE at>?").bind(now - 3600000).first()).n;
    await db.prepare("DELETE FROM inquiry_notify WHERE at<?").bind(now - 86400000).run();
    if (n > NOTIFY.perHour) return "limited";
    const EmailMessage = deps.EmailMessage || (await import("cloudflare:email")).EmailMessage;
    await sender.send(new EmailMessage(NOTIFY.from, NOTIFY.to, buildMime(now)));
    return "sent";
  } catch (e) {
    return "error";
  }
}

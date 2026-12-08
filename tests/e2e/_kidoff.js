/* 200: H-01 B안 — 앱 원본에 'const KID_OFF = true' 가 있으면 아이 정보 기능이 쉬는 중.
   아이 등록 화면을 직접 쓰는 옛 시험은 이때 '건너뜀'으로 표시하고, 대신 kidoff200 시험이 차단을 확인한다.
   다시 켜면(false) 옛 시험이 그대로 다시 돈다. */
const fs = require("fs"), path = require("path");
const KID_OFF = /const KID_OFF = true;/.test(fs.readFileSync(path.resolve(__dirname, "../../app/index.html"), "utf8"));
module.exports = { KID_OFF, WHY: "200: 아이 정보 기능 쉼(KID_OFF) — kidoff200 시험이 대신 확인" };

"""292: 도서관 표준데이터 호출 키 보호 — https 만, 다른 주소로 옮기기 차단, 오류 기록에 키 없음. 가짜 키·내 컴퓨터 안 가짜 서버(인터넷 불필요).
실행: CITY=유성 python3 tests/unit/libs292.py"""
import os, sys, threading, http.server, urllib.request as ur, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ.setdefault("CITY", "유성"); FAKE = "FAKE+LIBKEY/xyz=="
import libs
fails = []
def chk(ok, m): print(("통과 | " if ok else "실패 | ") + m); ok or fails.append(m)
src = open(libs.__file__, encoding="utf-8").read()
chk("http://api.data.go.kr" not in src and "https://api.data.go.kr/openapi/tn_pubr_public_lbrry_api" in src, "도서관 표준데이터 주소 https")
chk("_NO_REDIRECT.open(" in src and "urllib.request.urlopen(urllib.request.Request(\"https://api.data.go.kr" not in src, "옮기기 차단 열기로 호출")
hits = []
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        hits.append(self.path); self.send_response(302); self.send_header("Location", "http://127.0.0.1:%d/x?serviceKey=%s" % (P, FAKE)); self.end_headers()
s = http.server.HTTPServer(("127.0.0.1", 0), H); P = s.server_address[1]; threading.Thread(target=s.serve_forever, daemon=True).start()
try:
    libs._NO_REDIRECT.open(ur.Request("http://127.0.0.1:%d/a" % P), timeout=5); moved = True; m = ""
except Exception as e:
    moved = False; m = libs._safe_err(e)
chk(not moved and len(hits) == 1 and m == "HTTP 302", "302 이동을 따라가지 않음(옮긴 주소 요청 0건) → %s" % m)
for e in [ur.HTTPError("https://x/?serviceKey=" + FAKE, 500, FAKE, {}, None), ur.URLError(FAKE), ValueError(FAKE + urllib.parse.quote(FAKE))]:
    t = libs._safe_err(e); chk(FAKE[:6] not in t and "serviceKey" not in t, "오류 기록 '%s' 에 키 없음" % t)
chk('str(e)[:80]' not in src, "예전 '오류 문구 그대로 출력' 제거")
s.shutdown(); print("합계: 실패", len(fails)); sys.exit(1 if fails else 0)

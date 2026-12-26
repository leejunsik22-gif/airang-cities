"""292 v5: 인증키 보호 — 다른 주소로 옮기기(3xx) 차단, 오류 기록에 키·주소 없음, https 아닌 주소 호출 안 함. 가짜 키·내 컴퓨터 안 가짜 서버만 씀(인터넷 불필요).
실행: CITY=유성 python3 tests/unit/weather292b.py"""
import os, sys, io, contextlib, threading, http.server, ssl, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ.setdefault("CITY", "유성"); FAKE = "FAKE+KEY/abc=="; os.environ["WEATHER_KEY"] = FAKE
import importlib, weather as w
w = importlib.reload(w); w.time.sleep = lambda s: None
fails = []
def chk(ok, m): print(("통과 | " if ok else "실패 | ") + m); ok or fails.append(m)
hits = []
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        hits.append(self.path)
        if self.path.startswith("/redir"):
            self.send_response(302); self.send_header("Location", "http://127.0.0.1:%d/plain?serviceKey=x" % PORT); self.end_headers()
        elif self.path.startswith("/echo"):
            self.send_response(500); self.end_headers(); self.wfile.write(self.path.encode())
        else:
            self.send_response(200); self.end_headers(); self.wfile.write(b'{"ok":1}')
srv = http.server.HTTPServer(("127.0.0.1", 0), H); PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
def run(url):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): r = w.get_json(url, {"a": 1}, tries=2)
    return r, buf.getvalue()
# ① https 가 아닌 주소는 아예 호출하지 않음
n0 = len(hits); r, out = run("http://127.0.0.1:%d/plain" % PORT)
chk(r is None and len(hits) == n0, "http 주소는 호출 자체를 안 함")
# ② 다른 주소로 옮기기(302) 차단 — 시험을 위해 https 검사만 잠깐 끄고 내 컴퓨터 서버로
orig = w.get_json.__code__
src = open(w.__file__, encoding="utf-8").read()
chk("class _NoRedirect" in src and "_OPENER.open(" in src and "urllib.request.urlopen(" not in src.split("def get_json")[1].split("def ")[0], "모든 호출이 옮기기 차단 열기(_OPENER)를 씀")
import urllib.request as ur
req = ur.Request("http://127.0.0.1:%d/redir" % PORT)
n0 = len(hits)
try:
    w._OPENER.open(req, timeout=5); moved = True
except Exception as e:
    moved = False; msg = w._safe_err(e)
chk(not moved and len(hits) == n0 + 1, "302 응답을 따라가지 않음(옮긴 주소로 요청 0건) → %s" % (msg if not moved else "따라감"))
# ③ 오류 기록에 키·주소 없음
for e in [ur.HTTPError("https://x/?serviceKey=" + urllib.parse.quote(FAKE, safe=""), 500, "err " + FAKE, {}, None), ur.URLError("timed out " + FAKE), ValueError(FAKE)]:
    m = w._safe_err(e)
    chk(FAKE not in m and urllib.parse.quote(FAKE, safe="") not in m and "serviceKey" not in m and "http" not in m.lower().replace("http ", ""), "오류 기록 '%s' 에 키·주소 없음" % m)
chk('raw[:200]' not in src, "응답 본문을 오류 기록에 옮겨 적지 않음")
chk(all(u.startswith("https://") for u in (w.FCST, w.AIR_FC, w.AIR_NOW)), "기상청·에어코리아 주소 모두 https")
chk("CALLS" in src and "재시도 포함" in src, "실제 호출 수(재시도 포함)를 기록에 남김")
# 292 v6
ENC = urllib.parse.quote(FAKE, safe="")
buf = io.StringIO()
with contextlib.redirect_stdout(buf): r = w.items({"response": {"header": {"resultCode": "30", "resultMsg": "SERVICE KEY IS NOT REGISTERED " + ENC + " " + FAKE}}})
chk(r == [] and FAKE not in buf.getvalue() and ENC not in buf.getvalue() and "30" in buf.getvalue(), "결과 오류 문구(resultMsg)에 키가 섞여 와도 기록에 안 남음(결과 코드만) → %s" % buf.getvalue().strip())
r, out = run("https://evil.example/" )
chk(r is None and "공식" in out, "공공데이터포털 공식 https 주소가 아니면 호출 안 함")
chk('rc = main()' in src.replace(open(w.__file__, encoding="utf-8").read(), src) or "finally:" in open(w.__file__, encoding="utf-8").read(), "실패해도 호출 시도 수를 기록(finally)")
# 292 v7: 결과 코드도 허용된 값(숫자 3자리 이하)만
for bad in [FAKE[:4], "1\n" + FAKE, ENC[:4], "abcd", "１２"]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): w.items({"response": {"header": {"resultCode": bad, "resultMsg": FAKE}}})
    o = buf.getvalue()
    chk("알 수 없음" in o and FAKE[:3] not in o and o.count("\n") == 1, "이상한 결과 코드 %r → 고정 문구만 → %s" % (bad, o.strip()))
buf = io.StringIO()
with contextlib.redirect_stdout(buf): w.items({"response": {"header": {"resultCode": "22", "resultMsg": FAKE}}})
chk(buf.getvalue().strip() == "결과 코드: 22", "정상 숫자 코드(22)는 그대로 → %s" % buf.getvalue().strip())
print("합계: 실패", len(fails)); srv.shutdown(); sys.exit(1 if fails else 0)

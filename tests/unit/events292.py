"""292(피트 v07 지적): 행사 수집기 — 키가 들어간 오류·응답이 기록에 남지 않음, 관광공사 호출은 옮기기 안 따라감. 가짜 키·로컬 가짜 서버(인터넷 불필요).
실행: CITY=유성 python3 tests/unit/events292.py"""
import os, sys, io, contextlib, threading, http.server, urllib.parse, urllib.request as ur
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ.setdefault("CITY", "유성"); FAKE = "FAKE+TOURKEY/q=="; ENC = urllib.parse.quote(FAKE, safe="")
os.environ["TOUR_KEY"] = FAKE
import events as ev
ev.time.sleep = lambda s: None
fails = []
def chk(ok, m): print(("통과 | " if ok else "실패 | ") + m); ok or fails.append(m)
hits = []
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        hits.append(self.path)
        if self.path.startswith("/redir"):
            self.send_response(302); self.send_header("Location", "http://127.0.0.1:%d/plain?serviceKey=%s" % (P, ENC)); self.end_headers()
        else:
            self.send_response(500); self.end_headers(); self.wfile.write(("ERR " + ENC).encode())
s = http.server.HTTPServer(("127.0.0.1", 0), H); P = s.server_address[1]; threading.Thread(target=s.serve_forever, daemon=True).start()
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    try: ev.get("http://127.0.0.1:%d/redir?serviceKey=%s" % (P, ENC), tries=2, follow=False)
    except Exception as e: last = str(e)
o = buf.getvalue()
chk(all(not h.startswith("/plain") for h in hits), "follow=False: 302 이동을 따라가지 않음")
chk(FAKE[:6] not in o and ENC[:8] not in o and FAKE[:6] not in last and ENC[:8] not in last, "다시 시도·실패 문구에 키(원문·인코딩) 없음 → %s / %s" % (o.strip().replace("\n", " "), last))
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    try: ev.get("http://127.0.0.1:%d/err?serviceKey=%s" % (P, ENC), tries=1)
    except Exception: pass
chk(ENC[:8] not in buf.getvalue(), "HTTP 500 오류 기록에 키 없음 → %s" % buf.getvalue().strip())
for d in [{"response": {"header": {"resultCode": "0000"}}}, {"response": {"header": {"resultCode": ENC}}}, {"x": FAKE}]:
    c = ev._safe_code(d); chk(FAKE[:6] not in c and ENC[:6] not in c, "결과 코드 기록 '%s' 에 키 없음" % c)
src = open(ev.__file__, encoding="utf-8").read()
chk('replace(TOUR_KEY, "***")' not in src and 'str(data)[:200]' not in src, "예전 '응답·오류 그대로 출력' 제거(관광공사)")
chk('follow=False' in src.split("def tour_festivals")[1].split("def ")[0], "관광공사 호출은 follow=False")
chk("KOPIS_API_HTTP" not in src and "http://kopis" not in src, "293: KOPIS 는 https 만(http 다시 시도 없음)")
chk('print("  KOPIS 응답:", msg' not in src, "293: KOPIS 오류 문구 기록 안 함")
s.shutdown(); print("합계: 실패", len(fails)); sys.exit(1 if fails else 0)

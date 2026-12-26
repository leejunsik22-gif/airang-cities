"""292(피트 v07 지적): 같은 공공데이터포털 키를 쓰는 수집기 5개 — 키 붙인 호출은 옮기기 차단, 오류 기록에 오류 문구·응답 본문을 그대로 쓰지 않음.
실행: CITY=유성 python3 tests/unit/keylog292.py"""
import os, re, sys, urllib.error, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ.setdefault("CITY", "유성")
ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
FAKE = "FAKE+K/9=="; ENC = urllib.parse.quote(FAKE, safe="")
fails = []
def chk(ok, m): print(("통과 | " if ok else "실패 | ") + m); ok or fails.append(m)
bad = re.compile(r'print\([^\n]*(,\s*e\)|str\(e\)|\{e\}|str\(data\)|txt\[|raw\[:)')
for f in ["weather.py", "libs.py", "hospitals.py", "benefits.py", "events.py"]:
    src = open(os.path.join(ROOT, f), encoding="utf-8").read()
    hits = [l.strip()[:80] for l in src.splitlines() if bad.search(l)]
    chk(not hits, f"{f}: 오류 문구·응답 본문을 그대로 출력하는 줄 없음 {hits}")
    chk("http://apis.data.go.kr" not in src and "http://api.data.go.kr" not in src, f"{f}: 공공데이터포털 http 주소 없음")
    chk("_NO_REDIRECT" in src or "_OPENER" in src, f"{f}: 옮기기 차단 열기 있음")
import hospitals, benefits
for m in (hospitals, benefits):
    for e in [urllib.error.HTTPError("https://x/?serviceKey=" + ENC, 403, FAKE, {}, None), urllib.error.URLError(FAKE), ValueError(ENC), RuntimeError("[안전] 고정 문구")]:
        t = m._safe_err(e); chk(FAKE[:5] not in t and ENC[:5] not in t, f"{m.__name__}: 오류 기록 '{t}' 에 키 없음")
# 피트 v07 재현: 서버 오류 문구에 키가 실려 와도 get() 이 올리는 예외 문구에 키가 없음
for m in (hospitals, benefits):
    m.time.sleep = lambda s: None
    def boom(req, timeout=None, _m=m): raise urllib.error.HTTPError(req.full_url, 403, "SERVICE KEY " + ENC + " " + FAKE, {}, None)
    m._NO_REDIRECT = type("Boom", (), {"open": staticmethod(boom)})()
    try:
        m.get("https://apis.data.go.kr/x", {"a": 1}, tries=1) if m is benefits else m.get("https://apis.data.go.kr/x", {"a": 1}, tries=1)
        msg = "예외 없음"
    except Exception as e:
        msg = str(e)
    chk(FAKE[:5] not in msg and ENC[:5] not in msg and "serviceKey" not in msg.lower(), f"{m.__name__}.get 이 올린 예외 '{msg}' 에 키·주소 없음")
# 292 v12(피트 v08 재현 2건)
try:
    hospitals.xml_items("<response><header><resultCode>30</resultCode><resultMsg>SERVICE KEY " + ENC + " " + FAKE + "</resultMsg></header></response>"); x = "예외 없음"
except Exception as e:
    x = hospitals._safe_err(e) + " | " + str(e)
chk(FAKE[:5] not in x and ENC[:5] not in x and "30" in x, f"hospitals.xml_items 결과 오류: 결과 문구 안 싣고 코드만 → {x}")
try:
    hospitals.xml_items("<response><header><resultCode>" + ENC + "</resultCode></header></response>"); y = "예외 없음"
except Exception as e:
    y = str(e)
chk(ENC[:5] not in y and "알 수 없음" in y, f"이상한 결과 코드는 고정 문구 → {y}")
for m in (hospitals, benefits):
    t = m._safe_err(RuntimeError("[안전] " + FAKE + ENC))
    chk(FAKE[:5] not in t and ENC[:5] not in t, f"{m.__name__}: 바깥에서 만든 '[안전]…' 글은 믿지 않음 → {t}")
print("합계: 실패", len(fails)); sys.exit(1 if fails else 0)

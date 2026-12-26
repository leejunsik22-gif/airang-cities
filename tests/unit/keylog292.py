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
print("합계: 실패", len(fails)); sys.exit(1 if fails else 0)

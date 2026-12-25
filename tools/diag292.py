"""292 진단(읽기 전용, 한 번 실행): 대전 5개 구 기상청 02·05시 발표의 '오늘' TMN·TMX·시간별 기온 + 에어코리아 대전 미세먼지 예보 등급을 기록에 출력.
저장소에 아무것도 쓰지 않음. 인증키·요청 주소는 출력하지 않음(오류 문구의 키는 가림)."""
import os, sys, urllib.parse
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KEY = os.environ.get("WEATHER_KEY", "").strip()
if not KEY: print("키 없음 — 중단"); sys.exit(1)
import weather as w
_orig = w.get_json
def safe_get(url, params, tries=2):   # 호출 수 최소(재시도 2번), 오류 문구에서 키(원문·인코딩) 가림
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): r = _orig(url, params, tries)
    print(buf.getvalue().replace(KEY, "***").replace(urllib.parse.quote(KEY), "***").replace(urllib.parse.quote_plus(KEY), "***"), end="")
    return r
w.get_json = safe_get
today = os.environ.get("DIAG_DATE") or datetime.now(w.KST).strftime("%Y%m%d"); calls = 0   # DIAG_DATE: 확인할 발표 날짜(기상청은 하루 전 발표까지 조회 가능)
print(f"진단 날짜 {today} · 실행 {datetime.now(w.KST):%H:%M} KST")
for c in ["대전동구", "대전중구", "대전서구", "유성", "대덕"]:
    nx, ny = w.KMA_GRID[c]
    for bt in ("0200", "0500"):
        rows = w.forecast(nx, ny, today, bt); calls += 1
        t = [r for r in rows if r.get("fcstDate") == today]
        g = lambda cat: [(r["fcstTime"], r["fcstValue"]) for r in t if r["category"] == cat]
        tmp = g("TMP")
        print(f"{c} 격자({nx},{ny}) {bt}발표: 전체 {len(rows)}건·오늘 {len(t)}건 | TMN {g('TMN') or '없음'} | TMX {g('TMX') or '없음'} | 시간별 최저 {min((float(v) for _, v in tmp), default=None)} 최고 {max((float(v) for _, v in tmp), default=None)} | 06시 {dict(tmp).get('0600')} 15시 {dict(tmp).get('1500')}")
    s = w.summarize(today, w.forecast(nx, ny, today, "0500"), w.forecast(nx, ny, today, "0200"), "0757"); calls += 2
    print(f"{c} 새 계산(05시+02시) → {s}")
air = w.air_forecast(f"{today[:4]}-{today[4:6]}-{today[6:]}", "대전"); calls += 2
print("에어코리아 대전 예보 등급:", air or "없음")
print(f"기상청·에어코리아 호출 수(재시도 제외): {calls}")

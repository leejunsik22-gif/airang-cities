"""오늘 아침 체크용 날씨·미세먼지 수집기

1) 기상청_단기예보 조회서비스 (최저·최고 기온, 하늘, 비 올 확률)
2) 한국환경공단_에어코리아_대기오염정보 (오늘 미세먼지·초미세먼지 예보, 안 되면 실시간 측정값)
공공데이터포털 인증키 하나로 둘 다 쓴다 (GitHub Secret: WEATHER_KEY).
결과는 output/weather.json 으로 저장한다. 실패하면 이전 파일을 그대로 둔다.
"""

import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request
import urllib.error
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
KEY = os.environ.get("WEATHER_KEY", "").strip()
CITY = os.environ.get("CITY", "용인").strip()

# 시청 위치 (위도, 경도), 에어코리아 측정소 이름 후보, 예보 권역
PLACES = {
    "용인": {"lat": 37.2411, "lon": 127.1776, "stations": ["김량장동", "삼가동", "기흥", "수지", "구성동", "신갈동", "모현읍", "백암면", "고림동", "상현동", "동천동"], "region": "경기남부"},
    "성남": {"lat": 37.4200, "lon": 127.1265, "stations": ["정자동", "수내동", "운중동", "대왕판교로(백현동)", "단대동", "복정동", "상대원동", "성남대로(모란역)"], "region": "경기남부"},
    "수원": {"lat": 37.2636, "lon": 127.0286, "stations": ["인계동", "광교동", "신풍동", "고색동", "천천동", "영통동", "호매실동", "우만동"], "region": "경기남부"},
}
FCST = "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst"
AIR_FC = "https://apis.data.go.kr/B552584/ArpltnInforInqireSvc/getMinuDustFrcstDspth"
try:
    import city as _cc0
    AIR_SIDO = _cc0.SIDO["air"]
except (ImportError, SystemExit):
    AIR_SIDO = "경기"
AIR_NOW = "https://apis.data.go.kr/B552584/ArpltnInforInqireSvc/getCtprvnRltmMesureDnsty"


def key_param():
    # 공공데이터포털 '인코딩 키'(%가 들어 있음)도, '디코딩 키'도 받아 준다
    return KEY if "%" in KEY else urllib.parse.quote(KEY, safe="")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """292 v5(피트 보안 지적): 다른 주소로 옮기라는 응답(3xx)을 따라가지 않는다 — https 에서 http 나 다른 서버로 키가 넘어가는 일 차단"""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "redirect blocked", headers, fp)
_OPENER = urllib.request.build_opener(_NoRedirect)
CALLS = {"n": 0}   # 292 v5: 재시도를 포함한 실제 호출 수(기록용)
# 318(2026-12-31 대표 승인·피트 보완 조건): 기상청 서버 연결 장애로 작업이 20분 제한에 걸려 '취소'되던 문제(12-31 10:16·12:08) 대응
#  - 요청 하나 12초·재시도 3번(이전 20초·4번)  - WX_DEADLINE(전체 시간 예산, 초 단위 시각)을 넘길 요청은 시작하지 않음
#  - WX_QUICK=1: 앞 구가 연결 장애였을 때 첫 요청을 1번·10초로만 시도해 '이 구도 같은 연결 장애인지' 빨리 확인
#  - 종료 코드: 0 성공 · 2 수집 실패(자료 부족) · 3 수집 실패(서버 연결 장애) · 4 미시도/중단(시간 예산) — 실패면 출력 파일을 만들지 않아 직전 공개본 유지
REQ_TIMEOUT, QUICK_TIMEOUT = 12, 10
try:
    DEADLINE = float(os.environ.get("WX_DEADLINE", "0") or 0)
except ValueError:
    DEADLINE = 0.0
QUICK = os.environ.get("WX_QUICK", "") == "1"
STATE = {"ok": 0, "conn_fail": 0, "other_fail": 0, "deadline": False, "first_done": False}


def _is_conn(e):
    """연결 장애(응답 자체가 없음): 시간 초과·연결 거부·이름 못 찾음. HTTP 오류 코드(서버가 답은 함)는 아님."""
    if isinstance(e, urllib.error.HTTPError):
        return False
    return isinstance(e, (urllib.error.URLError, TimeoutError, ConnectionError, OSError))


def _safe_err(e):
    """292 v5: 오류 기록에는 오류 종류·상태 번호만. 주소·인증키(원문·인코딩)는 절대 출력하지 않는다."""
    if isinstance(e, urllib.error.HTTPError):
        return f"HTTP {e.code}"
    if isinstance(e, urllib.error.URLError):
        r = getattr(e, "reason", None)
        return f"연결 오류({type(r).__name__ if r is not None else 'URLError'})"
    return type(e).__name__


def get_json(url, params, tries=3):   # 2026-11-03: 기상청 응답 지연 → 짧게 여러 번 / 318: 12초·3번·시간 예산·빠른 확인
    if not url.startswith("https://apis.data.go.kr/"):   # 292 v6: 공공데이터포털 공식 https 주소만
        print("  응답 오류: 공식 https 주소가 아니어서 호출하지 않음"); return None
    full = url + "?serviceKey=" + key_param() + "&" + urllib.parse.urlencode(params)
    last, conn_only = "", True
    quick = QUICK and not STATE["first_done"]   # 318: 빠른 확인은 이 구의 첫 요청에만
    STATE["first_done"] = True
    n, timeout = (1, QUICK_TIMEOUT) if quick else (tries, REQ_TIMEOUT)
    for i in range(n):
        if DEADLINE and time.time() + timeout + 1 > DEADLINE:   # 318: 시간 예산을 넘길 요청은 시작하지 않음
            STATE["deadline"] = True; last = last or "시간 예산 초과(요청 시작 안 함)"; conn_only = False
            break
        CALLS["n"] += 1
        try:
            req = urllib.request.Request(full, headers={"User-Agent": "Mozilla/5.0 (edu-collector weather)"})
            with _OPENER.open(req, timeout=timeout) as res:
                if not res.geturl().startswith("https://"):
                    raise urllib.error.URLError("non-https")
                raw = res.read().decode("utf-8", errors="replace")
            try:
                js = json.loads(raw); STATE["ok"] += 1
                return js
            except ValueError:
                last = "JSON 아님(응답 형식 오류)"; conn_only = False   # 292 v5: 응답 본문은 기록하지 않음(키가 되돌아올 수 있음)
        except Exception as e:
            last = _safe_err(e)
            if not _is_conn(e): conn_only = False
        if i < n - 1:
            time.sleep(3 * (i + 1))   # 318: 3·6초(이전 5·10·15초)
    if last:
        print("  응답 오류:", last)
    if conn_only and last:
        STATE["conn_fail"] += 1
    else:
        STATE["other_fail"] += 1
    return None


def items(js):
    try:
        head = js["response"]["header"]
        if str(head.get("resultCode")) not in ("00", "0"):
            rc = str(head.get("resultCode"))
            print("  결과 코드:", rc if rc.isascii() and rc.isdigit() and len(rc) <= 3 else "알 수 없음")   # 292 v7(피트 지적): 숫자 3자리 이하 코드만, 그 밖은 고정 문구. 결과 문구(resultMsg)는 출력 안 함
            return []
        it = js["response"]["body"]["items"]
        if isinstance(it, dict):
            it = it.get("item", [])
        return it or []
    except Exception:
        return []


# 277 v2(2026-12-24): 기상청 날씨누리 구 화면(digital-forecast.do?code=30xx0000000)과 같은 격자.
# 근거: 12-24 20:00 발표, 12-25 시간별 기온 24개·최저·최고를 날씨누리 구 화면과 격자 15곳 대조(읽기 전용 진단 airang-cities diag-277) —
# 아래 격자만 24시간 모두 일치. 구청 위경도로 계산한 격자(서구·유성 67,101 / 대덕 68,100)는 최고 기온이 1도씩 달랐다.
KMA_GRID = {"대전동구": (68, 100), "대전중구": (68, 100), "대전서구": (67, 99), "유성": (68, 101), "대덕": (68, 101)}


def to_grid(lat, lon):
    """기상청 격자(nx, ny) 변환 (기상청 공식 람베르트 투영 공식)"""
    RE, GRID, SLAT1, SLAT2, OLON, OLAT, XO, YO = 6371.00877, 5.0, 30.0, 60.0, 126.0, 38.0, 43, 136
    D = math.pi / 180.0
    re = RE / GRID
    s1, s2, olon, olat = SLAT1 * D, SLAT2 * D, OLON * D, OLAT * D
    sn = math.log(math.cos(s1) / math.cos(s2)) / math.log(math.tan(math.pi * 0.25 + s2 * 0.5) / math.tan(math.pi * 0.25 + s1 * 0.5))
    sf = math.tan(math.pi * 0.25 + s1 * 0.5) ** sn * math.cos(s1) / sn
    ro = re * sf / math.tan(math.pi * 0.25 + olat * 0.5) ** sn
    ra = re * sf / math.tan(math.pi * 0.25 + lat * D * 0.5) ** sn
    th = lon * D - olon
    th = (th + 2 * math.pi) % (2 * math.pi)
    if th > math.pi:
        th -= 2 * math.pi
    th *= sn
    return int(ra * math.sin(th) + XO + 0.5), int(ro - ra * math.cos(th) + YO + 0.5)


def latest_base(now):
    """발표 시각(02,05,08,...,23시) 중 지금 받을 수 있는 가장 최근 것 (발표 후 15분 여유)"""
    t = now - timedelta(minutes=15)
    for h in (23, 20, 17, 14, 11, 8, 5, 2):
        if t.hour >= h:
            return t.strftime("%Y%m%d"), f"{h:02d}00"
    y = t - timedelta(days=1)
    return y.strftime("%Y%m%d"), "2300"


def forecast(nx, ny, base_date, base_time):
    js = get_json(FCST, {"pageNo": 1, "numOfRows": 1000, "dataType": "JSON", "base_date": base_date, "base_time": base_time, "nx": nx, "ny": ny})
    return items(js) if js else []


SKY = {"1": ("맑음", "☀️"), "3": ("구름 많음", "⛅"), "4": ("흐림", "☁️")}
PTY = {"1": ("비", "🌧️"), "2": ("비 또는 눈", "🌨️"), "3": ("눈", "❄️"), "4": ("소나기", "🌦️")}


def summarize(today, rows_latest, rows_early, now_hhmm=None):
    """오늘 낮(7~19시) 기준 하늘·비 확률, 최저·최고 기온
    277 v2(기상청 날씨누리 대조, 2026-12-25): 하늘·비 확률은 낮 7~19시 전체로 본다
    ('남은 시간만' 방식은 대조에서 더 어긋나 되돌림). now_hhmm 은 기록용으로만 받는다.
    하늘 상태가 같은 수만큼 나오면 더 흐린 쪽(구름 많음·흐림)을 고른다."""
    by = {}
    for r in rows_latest + rows_early:
        if r.get("fcstDate") != today:
            continue
        by.setdefault(r["category"], {})
        by[r["category"]].setdefault(r["fcstTime"], r["fcstValue"])  # 최신 발표를 먼저 넣었으므로 최신 값이 우선
    start = "0700"   # 277 v2: '남은 시간만' 방식은 날씨누리 대조에서 더 어긋나 되돌림(낮 7~19시 전체)
    day = lambda cat: [(t, v) for t, v in sorted(by.get(cat, {}).items()) if start <= t <= "1900"]
    num = lambda v: float(str(v).replace("℃", "").strip())

    first = lambda cat: num(next(iter(by[cat].values()))) if by.get(cat) else None
    lo, hi = first("TMN"), first("TMX")
    # 292(2026-12-25 원인): 오늘 최저(TMN)는 02시 발표에만 있고 05시 발표부터는 빠진다. TMN 이 없을 때 하루 전체 시간별 기온(TMP)의
    # 가장 낮은 값을 쓰던 탓에, 12-25 처럼 밤에 찬 공기가 내려오면 밤 기온(-5~-6)이 '아침 최저'로 나왔다(02시 발표는 1도).
    # 292 v3(피트 지적): 기상청 공식 최저·최고(TMN·TMX)가 없으면 시간별 기온으로 대신 계산하지 않고 만들지 않는다(직전 공개본 유지).
    if lo is None or hi is None:
        return None
    if lo > hi:   # 292 v2(피트 지적): 자료가 빠져 최저가 최고보다 높게 나오면 만들지 않음(직전 공개본 유지)
        print(f"  최저({lo})가 최고({hi})보다 높아 날씨를 만들지 않음")
        return None

    # 292 v2(피트 지적): 낮(7~19시) 하늘(SKY)·비 확률(POP) 자료가 절반도 안 오면 '맑음·0%'로 잘못 보일 수 있어 만들지 않음
    if len(day("SKY")) < 7 or len(day("POP")) < 7:
        print(f"  낮 하늘·비 자료 부족(SKY {len(day('SKY'))}·POP {len(day('POP'))} / 13시간) → 만들지 않음")
        return None

    pops = [int(num(v)) for _, v in day("POP")]
    pty = [v for _, v in day("PTY") if str(v) != "0"]
    sky = [v for _, v in day("SKY")]
    if pty:
        code = max(set(pty), key=pty.count)
        label, icon = PTY.get(str(code), ("비", "🌧️"))
    else:
        code = max(set(sky), key=lambda c: (sky.count(c), str(c))) if sky else "1"   # 277: 같은 수면 더 흐린 쪽(코드 큰 쪽)
        label, icon = SKY.get(str(code), ("맑음", "☀️"))
    r5 = lambda x: int(math.floor(x + 0.5))   # 277: 2.5→3 (파이썬 round 는 2.5→2)
    return {"sky": label, "icon": icon, "lo": r5(lo), "hi": r5(hi), "pop": max(pops) if pops else 0}


def grade_pm10(v):
    return "좋음" if v <= 30 else "보통" if v <= 80 else "나쁨" if v <= 150 else "매우 나쁨"


def grade_pm25(v):
    return "좋음" if v <= 15 else "보통" if v <= 35 else "나쁨" if v <= 75 else "매우 나쁨"


def air_forecast(today, region):
    """오늘 미세먼지 예보 (권역별 등급). 'PM10' / 'PM25' 각각"""
    out = {}
    for code, k in (("PM10", "pm10"), ("PM25", "pm25")):
        js = get_json(AIR_FC, {"returnType": "json", "numOfRows": 100, "pageNo": 1, "searchDate": today, "InformCode": code})
        for it in items(js) if js else []:
            if it.get("informData") != today:
                continue
            for part in str(it.get("informGrade", "")).split(","):
                if ":" in part:
                    name, g = [x.strip() for x in part.split(":", 1)]
                    if name == region and g:
                        out[k] = g.replace("매우나쁨", "매우 나쁨")
            if k in out:
                break
    return out


def air_now(stations):
    """실시간 측정값 평균으로 등급 (예보가 없을 때)"""
    js = get_json(AIR_NOW, {"returnType": "json", "numOfRows": 200, "pageNo": 1, "sidoName": AIR_SIDO, "ver": "1.3"})
    p10, p25 = [], []
    for it in items(js) if js else []:
        if it.get("stationName") not in stations:
            continue
        for arr, f in ((p10, "pm10Value"), (p25, "pm25Value")):
            try:
                arr.append(float(it.get(f)))
            except (TypeError, ValueError):
                pass
    if js and not p10 and not p25:   # 측정소 이름이 하나도 안 맞으면 경기 측정소 이름을 기록에 남겨 고칠 수 있게
        print("  측정소 이름 확인 필요. 경기 측정소:", ", ".join(sorted({it.get("stationName", "") for it in items(js)}))[:1500])
    out = {}
    if p10:
        out["pm10"] = grade_pm10(sum(p10) / len(p10))
    if p25:
        out["pm25"] = grade_pm25(sum(p25) / len(p25))
    return out


def main():
    if not KEY:
        print("WEATHER_KEY 없음: 날씨 수집 건너뜀 (GitHub Secrets에 공공데이터포털 인증키를 WEATHER_KEY로 넣어 주세요)")
        return 0
    place = PLACES.get(CITY)
    if not place:
        try:
            import city as _c
            cc = _c.CITIES.get(CITY)
            if cc: place = {"lat": cc["lat"], "lon": cc["lon"], "stations": cc["stations"], "region": cc.get("region", "경기남부" if AIR_SIDO == "경기" else AIR_SIDO)}
        except SystemExit:
            pass
    if not place:
        print("모르는 도시:", CITY)
        return 1
    now = datetime.now(KST)
    today = now.strftime("%Y%m%d")
    nx, ny = KMA_GRID.get(CITY) or to_grid(place["lat"], place["lon"])
    print(f"{CITY} 격자 nx={nx} ny={ny}")

    bd, bt = latest_base(now)
    latest = forecast(nx, ny, bd, bt)
    print(f"  단기예보 {bd} {bt}: {len(latest)}건")
    used_base, fallback = (bd, bt), False
    if not latest and STATE["deadline"]:
        print("미시도: 시간 예산이 다 되어 이 구는 요청하지 않았어요. 이전 파일을 그대로 둡니다."); return 4
    if not latest and STATE["ok"] == 0 and STATE["conn_fail"] > 0 and STATE["other_fail"] == 0:   # 318: 서버가 아예 응답하지 않음 → 한 발표 전·02시 자료도 같은 서버라 더 기다리지 않음
        print("수집 실패: 기상청 서버 연결 장애(응답 없음). 이전 파일을 그대로 둡니다."); return 3
    if not latest:   # 최신 발표가 안 오면(발표 직후 서버 혼잡) 한 발표 전 것으로 — 3시간 전 자료라도 '없음'보다 낫고, 그래도 없으면 이전 파일 유지
        bd2, bt2 = latest_base(now - timedelta(hours=3))
        if (bd2, bt2) != (bd, bt):
            latest = forecast(nx, ny, bd2, bt2)
            print(f"  단기예보(한 발표 전) {bd2} {bt2}: {len(latest)}건")
            used_base, fallback = (bd2, bt2), bool(latest)
    if latest:   # 대체 자료라도 발표 시각이 7시간 넘게 지났으면 쓰지 않음(발표 간격 3h+여유 15분+한 발표 전 3h = 최대 6.5h; 검문 max_age 1일과 별개로 수집 단계에서 차단)
        base_dt = datetime.strptime(used_base[0] + used_base[1], "%Y%m%d%H%M").replace(tzinfo=KST)
        if (now - base_dt).total_seconds() > 7 * 3600:
            print(f"  발표 {base_dt:%m-%d %H:%M} 자료는 7시간 넘게 지나 사용하지 않음 → 이전 파일 유지")
            latest = []
    if not latest and STATE["deadline"]:
        print("미시도: 시간 예산이 다 되어 이 구는 끝까지 받지 못했어요. 이전 파일을 그대로 둡니다."); return 4
    if not latest and STATE["ok"] == 0 and STATE["conn_fail"] > 0:   # 318: 한 발표 전 자료까지 연결 장애
        print("수집 실패: 기상청 서버 연결 장애(응답 없음). 이전 파일을 그대로 둡니다."); return 3
    early = []
    # 292: 오늘 최저(TMN)는 02시 발표에만 들어 있다(05시 발표엔 없음 — 277 의 '05시가 더 새것' 가정이 틀렸음). 그래서 늘 02시 발표를 함께 받는다.
    #      최고(TMX, 15시)도 02시 발표에 있으므로 오후·저녁 수집에서도 '남은 시간만의 최고'로 잘못 나오지 않는다.
    if not (bd == today and used_base == (today, "0200")) and (now.hour, now.minute) >= (2, 15):
        early = forecast(nx, ny, today, "0200")
        print(f"  단기예보 {today} 0200(오늘 최저·최고용): {len(early)}건")
    if not latest:   # 최신·대체 발표가 모두 없으면 새벽 자료만으로 만들지 않는다(오래된 하늘 상태를 '지금'처럼 보일 수 있음)
        print("날씨를 만들지 못했어요(단기예보 없음). 이전 파일을 그대로 둡니다.")
        return 2
    if STATE["deadline"]:   # 318: 02시 자료를 받다가 시간 예산이 끝나면 오늘 최저를 못 믿으므로 만들지 않음
        print("중단: 시간 예산이 다 되어 이 구는 끝까지 받지 못했어요. 이전 파일을 그대로 둡니다."); return 4
    w = summarize(today, latest, early, now.strftime("%H%M"))
    if not w:
        print("날씨를 만들지 못했어요. 이전 파일을 그대로 둡니다.")
        return 2   # 수집 실패를 작업 기록에 남기기 위한 코드(워크플로가 ::error 로 표시) — 공개 자료는 검문이 직전본 유지

    ymd = now.strftime("%Y-%m-%d")
    air = air_forecast(ymd, place["region"])
    if not air.get("pm10"):
        air = {**air_now(place["stations"]), **air}
    print("  날씨:", w, "미세먼지:", air)

    out = {"city": CITY, "date": ymd, "updated": now.strftime("%Y-%m-%d %H:%M"), "now": w,
           "base": f"{used_base[0][:4]}-{used_base[0][4:6]}-{used_base[0][6:]} {used_base[1][:2]}:{used_base[1][2:]}", "fallback": fallback}   # 기상청 발표 시각(대체 자료면 fallback=true) — 앱·관리자 표시용
    if air.get("pm10") or air.get("pm25"):   # 292(피트 지적): 미세먼지·초미세먼지 등급을 서로 대신 넣지 않음 — 없는 쪽은 빈칸
        out["air"] = {"pm10": air.get("pm10", ""), "pm25": air.get("pm25", "")}
    os.makedirs("output", exist_ok=True)
    with open("output/weather.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("저장: output/weather.json")
    return 0


if __name__ == "__main__":
    try:
        rc = main()
    finally:   # 292 v6(피트 지적): 성공·실패와 상관없이 재시도 포함 실제 호출 수를 기록
        print(f"  기상청·에어코리아 실제 호출 시도 수(재시도 포함): {CALLS['n']}")
    sys.exit(rc)

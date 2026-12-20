"""262 읽기 전용: 이미 등록된 비밀값으로 API 3종 상태만 확인(키 원문은 출력하지 않음). 각 1회 호출."""
import json, os, urllib.parse, urllib.request, re
def hit(url, p):
    try:
        with urllib.request.urlopen(url + "?" + urllib.parse.urlencode(p), timeout=30) as r: t = r.read().decode("utf-8", "replace")
        return "HTTP 200 · " + re.sub(r"\s+", " ", t)[:220]
    except urllib.error.HTTPError as e: return f"HTTP {e.code} · " + re.sub(r"\s+", " ", e.read().decode("utf-8", "replace"))[:160]
    except Exception as e: return "연결 오류 · " + str(e)[:100]
mask = lambda s: s.replace(os.environ.get("WEATHER_KEY", "#"), "<키>").replace(os.environ.get("TOUR_KEY", "#") or "#", "<키>").replace(os.environ.get("LIB_KEY", "#") or "#", "<키>").replace(os.environ.get("KINDER_KEY", "#") or "#", "<키>")
tk = os.environ.get("TOUR_KEY") or os.environ.get("WEATHER_KEY", "")
print("키 있음:", {k: bool(os.environ.get(k)) for k in ("TOUR_KEY", "WEATHER_KEY", "LIB_KEY", "KINDER_KEY")})
print("TourAPI:", mask(hit("https://apis.data.go.kr/B551011/KorService2/searchFestival2", {"serviceKey": tk, "MobileOS": "ETC", "MobileApp": "hyoforest", "_type": "json", "numOfRows": 1, "pageNo": 1, "eventStartDate": "20261201", "lDongRegnCd": "30"})))
print("정보나루:", mask(hit("https://data4library.kr/api/libSrch", {"authKey": os.environ.get("LIB_KEY", ""), "format": "json", "region": "25", "pageSize": 1})))
print("유치원알리미:", mask(hit("https://e-childschoolinfo.moe.go.kr/api/notice/basicInfo2.do", {"key": os.environ.get("KINDER_KEY", ""), "sidoCode": "30", "sggCode": "30170", "pageCnt": 1, "currentPage": 1})))

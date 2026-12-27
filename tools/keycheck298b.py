"""[클로드] 298b TOUR_KEY 맞춤 확인 — 원문·주소 출력 없음, 길이·지문 같음 여부·결과 코드만."""
import os, re, hashlib, urllib.parse, urllib.request, datetime, sys
W = os.environ.get("WEATHER_KEY", "").strip(); T = os.environ.get("TOUR_KEY", "").strip()
n = lambda k: urllib.parse.unquote(k)
same = bool(W and T and n(W) == n(T))
h = lambda k: hashlib.sha256(n(k).encode()).hexdigest()[:4]
print("지문 앞 4자 · W", h(W), "· T", h(T), flush=True)
print("두 키 같음(형식 무시):", "예" if same else "아니오", "· 길이 W", len(n(W)), "T", len(n(T)), flush=True)
class NoR(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
OP = urllib.request.build_opener(NoR); today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y%m%d")
def call(name, url, params, key):
    full = url + "?serviceKey=" + (key if "%" in key else urllib.parse.quote(key, safe="")) + "&" + urllib.parse.urlencode(params)
    for i in range(3):
        try:
            with OP.open(full, timeout=20) as r: body = r.read(3000).decode("utf-8", "ignore"); code = r.status
            rc = re.search(r'"resultCode"\s*:\s*"?(\d{1,4})', body) or re.search(r"<resultCode>(\d{1,4})</resultCode>", body)
            print(f"{name}: HTTP {code} · 결과코드 {rc.group(1) if rc else '알 수 없음'}", flush=True); return
        except urllib.error.HTTPError as e: print(f"{name}: HTTP {e.code}", flush=True); return
        except Exception as e: err = type(e).__name__
    print(f"{name}: 연결 오류({err}) 3회", flush=True)
call("기상청 단기예보(WEATHER_KEY 로)", "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst", {"pageNo": 1, "numOfRows": 1, "dataType": "JSON", "base_date": today, "base_time": "0500", "nx": 67, "ny": 100}, W)
call("기상청 단기예보(TOUR_KEY 로)", "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst", {"pageNo": 1, "numOfRows": 1, "dataType": "JSON", "base_date": today, "base_time": "0500", "nx": 67, "ny": 100}, T)
call("에어코리아(WEATHER_KEY 로)", "https://apis.data.go.kr/B552584/ArpltnInforInqireSvc/getCtprvnRltmMesureDnsty", {"sidoName": "대전", "returnType": "json", "numOfRows": 1, "pageNo": 1, "ver": "1.0"}, W)
call("약국(WEATHER_KEY 로)", "https://apis.data.go.kr/B552657/ErmctInsttInfoInqireService/getParmacyListInfoInqire", {"Q0": "대전광역시", "pageNo": 1, "numOfRows": 1}, W)
call("관광공사 행사(TOUR_KEY 로)", "https://apis.data.go.kr/B551011/KorService2/searchFestival2", {"MobileOS": "ETC", "MobileApp": "hyoforest", "_type": "json", "numOfRows": 1, "pageNo": 1, "eventStartDate": today, "lDongRegnCd": "30"}, T)

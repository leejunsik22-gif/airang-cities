"""[클로드] 298 새 공공데이터포털 키 확인(2026-12-27, 대표 재발급 뒤) — 읽기 전용 · 기록 커밋 없음.
키 원문·요청 주소는 찍지 않는다. 서비스 이름 · HTTP 코드 · 결과 코드(숫자만) · 받은 건수만."""
import os, json, re, ssl, urllib.parse, urllib.request, datetime
KST = datetime.timezone(datetime.timedelta(hours=9)); today = datetime.datetime.now(KST).strftime("%Y%m%d")
def enc(k): k = k.strip(); return k if "%" in k else urllib.parse.quote(k, safe="")
class NoR(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
OP = urllib.request.build_opener(NoR)
def call(name, url, params, key):
    if not key: print(f"{name}: 키 없음"); return
    full = url + "?serviceKey=" + enc(key) + "&" + urllib.parse.urlencode(params)
    try:
        with OP.open(full, timeout=40) as r: code, body = r.status, r.read(4000).decode("utf-8", "ignore")
    except urllib.error.HTTPError as e: code, body = e.code, ""
    except Exception as e: print(f"{name}: 연결 오류({type(e).__name__})"); return
    rc = re.search(r'"resultCode"\s*:\s*"?(\d{1,3})', body) or re.search(r"<resultCode>(\d{1,3})</resultCode>", body) or re.search(r"<returnReasonCode>(\d{1,3})</returnReasonCode>", body)
    tc = re.search(r'"totalCount"\s*:\s*"?(\d+)', body) or re.search(r"<totalCount>(\d+)</totalCount>", body)
    print(f"{name}: HTTP {code} · 결과코드 {rc.group(1) if rc else '알 수 없음'} · 전체 건수 {tc.group(1) if tc else '-'}")
W = os.environ.get("WEATHER_KEY", ""); T = os.environ.get("TOUR_KEY", "")
print("WEATHER_KEY 있음" if W else "WEATHER_KEY 없음", "· TOUR_KEY 있음" if T else "· TOUR_KEY 없음", "· 두 키 같음" if W and T and W.strip() == T.strip() else "· 두 키 다름(또는 한쪽 없음)", "· 형식만 다르고 같은 키(Encoding·Decoding)" if W and T and urllib.parse.unquote(W.strip()) == urllib.parse.unquote(T.strip()) else "· 풀어도 다른 키")
call("기상청 단기예보", "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst", {"pageNo": 1, "numOfRows": 1, "dataType": "JSON", "base_date": today, "base_time": "0500", "nx": 67, "ny": 100}, W)
call("에어코리아 실시간", "https://apis.data.go.kr/B552584/ArpltnInforInqireSvc/getCtprvnRltmMesureDnsty", {"sidoName": "대전", "returnType": "json", "numOfRows": 1, "pageNo": 1, "ver": "1.0"}, W)
call("심평원 병원", "https://apis.data.go.kr/B551182/hospInfoServicev2/getHospBasisList", {"pageNo": 1, "numOfRows": 1, "sidoCd": "250000", "_type": "json"}, W)
call("국립중앙의료원 병의원", "https://apis.data.go.kr/B552657/HsptlAsembySearchService/getHsptlMdcncListInfoInqire", {"Q0": "대전광역시", "pageNo": 1, "numOfRows": 1}, W)
call("국립중앙의료원 약국", "https://apis.data.go.kr/B552657/ErmctInsttInfoInqireService/getParmacyListInfoInqire", {"Q0": "대전광역시", "pageNo": 1, "numOfRows": 1}, W)
call("응급의료기관", "https://apis.data.go.kr/B552657/ErmctInfoInqireService/getEgytListInfoInqire", {"Q0": "대전광역시", "pageNo": 1, "numOfRows": 1}, W)
call("중앙부처 복지", "https://apis.data.go.kr/B554287/NationalWelfareInformationsV001/NationalWelfarelistV001", {"callTp": "L", "pageNo": 1, "numOfRows": 1, "srchKeyCode": "001"}, W)
call("지자체 복지", "https://apis.data.go.kr/B554287/LocalGovernmentWelfareInformations/LcgvWelfarelist", {"pageNo": 1, "numOfRows": 1, "ctpvNm": "대전광역시"}, W)
call("관광공사 행사(TOUR_KEY 또는 WEATHER_KEY)", "https://apis.data.go.kr/B551011/KorService2/searchFestival2", {"MobileOS": "ETC", "MobileApp": "hyoforest", "_type": "json", "numOfRows": 1, "pageNo": 1, "eventStartDate": today, "lDongRegnCd": "30"}, T or W)
call("관광공사 행사(WEATHER_KEY 로)", "https://apis.data.go.kr/B551011/KorService2/searchFestival2", {"MobileOS": "ETC", "MobileApp": "hyoforest", "_type": "json", "numOfRows": 1, "pageNo": 1, "eventStartDate": today, "lDongRegnCd": "30"}, W)
call("기상청 단기예보(TOUR_KEY 로)", "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst", {"pageNo": 1, "numOfRows": 1, "dataType": "JSON", "base_date": today, "base_time": "0500", "nx": 67, "ny": 100}, T)
call("에어코리아(TOUR_KEY 로)", "https://apis.data.go.kr/B552584/ArpltnInforInqireSvc/getCtprvnRltmMesureDnsty", {"sidoName": "대전", "returnType": "json", "numOfRows": 1, "pageNo": 1, "ver": "1.0"}, T)
call("약국(TOUR_KEY 로)", "https://apis.data.go.kr/B552657/ErmctInsttInfoInqireService/getParmacyListInfoInqire", {"Q0": "대전광역시", "pageNo": 1, "numOfRows": 1}, T)
import hashlib
_n = lambda k: urllib.parse.unquote(k.strip())
print("길이 W", len(_n(W)), "· T", len(_n(T)), "· 지문 앞 4자 같음" if hashlib.sha256(_n(W).encode()).hexdigest()[:4] == hashlib.sha256(_n(T).encode()).hexdigest()[:4] else "· 지문 다름")

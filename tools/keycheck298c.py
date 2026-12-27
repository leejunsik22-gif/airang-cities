"""[클로드] 298c 행사 자료 진단 — 키·주소 출력 없음. KOPIS https 되는지, 관광공사 지역 조건별 건수."""
import os, re, urllib.parse, urllib.request, datetime
KST = datetime.timezone(datetime.timedelta(hours=9)); now = datetime.datetime.now(KST)
d = lambda days: (now + datetime.timedelta(days=days)).strftime("%Y%m%d")
class NoR(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, hdrs, newurl): u = urllib.parse.urlsplit(newurl); raise urllib.error.HTTPError(req.full_url, code, "redirect→" + u.scheme + "://" + u.netloc + u.path, hdrs, fp)
OP = urllib.request.build_opener(NoR)
def get(name, base, q):
    try:
        with OP.open(base + "?" + q, timeout=25) as r: body = r.read(6000).decode("utf-8", "ignore"); code = r.status
    except urllib.error.HTTPError as e: print(f"{name}: HTTP {e.code} {e.msg if 'redirect' in str(e.msg) else ''}", flush=True); return
    except Exception as e: print(f"{name}: 연결 오류({type(e).__name__}: {str(e)[:60].replace(os.environ.get('KOPIS_KEY','~~'),'***')})", flush=True); return
    tc = re.search(r'"totalCount"\s*:\s*"?(\d+)', body) or re.search(r"<totalCount>(\d+)</totalCount>", body)
    n = body.count("<db>")
    rc = re.search(r"<returncode>(\d+)</returncode>", body)
    print(f"{name}: HTTP {code} · 전체 {tc.group(1) if tc else '-'} · db {n} · returncode {rc.group(1) if rc else '-'}", flush=True)
K = os.environ.get("KOPIS_KEY", "").strip(); T = os.environ.get("TOUR_KEY", "").strip()
print("KOPIS_KEY 길이", len(K), flush=True)
kq = urllib.parse.urlencode({"service": K, "stdate": d(0), "eddate": d(60), "cpage": 1, "rows": 5, "signgucode": "30"})
get("KOPIS https 대전", "https://www.kopis.or.kr/openApi/restful/pblprfr", kq)
get("KOPIS https 대전 유성", "https://www.kopis.or.kr/openApi/restful/pblprfr", urllib.parse.urlencode({"service": K, "stdate": d(0), "eddate": d(60), "cpage": 1, "rows": 5, "signgucode": "30", "signgucodesub": "3020"}))
tk = T if "%" in T else urllib.parse.quote(T, safe="")
base = "https://apis.data.go.kr/B551011/KorService2/searchFestival2"
common = "serviceKey=" + tk + "&MobileOS=ETC&MobileApp=hyoforest&_type=json&numOfRows=5&pageNo=1"
get("관광 areaCode=3 (지금 수집 방식)", base, common + "&eventStartDate=" + d(-90) + "&areaCode=3")
get("관광 lDongRegnCd=30", base, common + "&eventStartDate=" + d(-90) + "&lDongRegnCd=30")
get("관광 lDongRegnCd=30 유성 30200", base, common + "&eventStartDate=" + d(-90) + "&lDongRegnCd=30&lDongSignguCd=200")
get("관광 lDongRegnCd=30 대덕 230", base, common + "&eventStartDate=" + d(-90) + "&lDongRegnCd=30&lDongSignguCd=230")
get("관광 lDongRegnCd=30 대덕 230 (100줄)", base, common.replace("numOfRows=5", "numOfRows=100") + "&eventStartDate=" + d(-90) + "&lDongRegnCd=30&lDongSignguCd=230")

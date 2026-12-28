"""[클로드] 308 국민체육진흥공단 공공체육시설 상세정보 API 확인(읽기 전용 · 커밋 없음).
키 원문·요청 주소는 찍지 않는다. HTTP 코드·결과코드·건수·항목 이름·대전 표본(시설 이름·업종·구)만."""
import os, json, re, urllib.parse, urllib.request
K = os.environ.get("WEATHER_KEY", "").strip()
def enc(k): return k if "%" in k else urllib.parse.quote(k, safe="")
BASE = "https://apis.data.go.kr/B551014"
def get(path, p):
    u = BASE + path + "?serviceKey=" + enc(K) + "&" + urllib.parse.urlencode(p)
    try:
        with urllib.request.urlopen(u, timeout=40) as r: return r.status, r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e: return e.code, e.read(600).decode("utf-8", "ignore")
    except Exception as e: return 0, type(e).__name__
print("키", "있음" if K else "없음")
for path in ["/SRVC_SFMS_FACIL_INFO/TODZ_SFMS_FACIL_INFO", "/SRVC_SFMS_FACIL_INFO/TODZ_API_SFMS_FACIL_INFO", "/SRVC_API_SFMS_FACI/TODZ_API_SFMS_FACI", "/SRVC_SFMS_FACIL_INFO/TODZ_SFMS_FACIL_INFO_I"]:
    c, b = get(path, {"pageNo": 1, "numOfRows": 5, "resultType": "json", "fmng_cp_nm": "대전광역시"})
    rc = re.search(r'"resultCode"\s*:\s*"?(\w+)', b); tc = re.search(r'"totalCount"\s*:\s*"?(\d+)', b)
    print(f"경로[{path or '기본'}]: HTTP {c} · 결과코드 {rc.group(1) if rc else '-'} · 전체 {tc.group(1) if tc else '-'} · 앞부분 {re.sub(r'serviceKey=[^&\"]+', 'serviceKey=***', b[:300])!r}")
    if c == 200 and tc:
        try:
            j = json.loads(b); items = j.get("response", j).get("body", {}).get("items", {})
            items = items.get("item", items) if isinstance(items, dict) else items
            if isinstance(items, dict): items = [items]
            if items: print("항목 이름:", sorted(items[0].keys()))
            for it in items[:5]: print("  표본:", {k: it.get(k) for k in it if re.search(r"nm|addr|fcob|ftype|cpb", k)})
        except Exception as e: print("풀기 실패", type(e).__name__)
        break

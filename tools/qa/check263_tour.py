"""263 읽기 전용: 새 TOUR_KEY 로 TourAPI 대전 행사정보 실제 호출 1회(키 원문 출력 안 함, 자료 저장 안 함)."""
import json, os, re, urllib.parse, urllib.request
k = os.environ.get("TOUR_KEY", "")
print("TOUR_KEY 있음:", bool(k))
p = {"serviceKey": k, "MobileOS": "ETC", "MobileApp": "hyoforest", "_type": "json",
     "numOfRows": 30, "pageNo": 1, "eventStartDate": "20261201", "lDongRegnCd": "30"}
try:
    with urllib.request.urlopen("https://apis.data.go.kr/B551011/KorService2/searchFestival2?" + urllib.parse.urlencode(p), timeout=40) as r:
        t = r.read().decode("utf-8", "replace")
except urllib.error.HTTPError as e:
    t = f"HTTP {e.code} " + e.read().decode("utf-8", "replace")
t = t.replace(k, "<키>") if k else t
try:
    b = json.loads(t)["response"]
    print("결과코드:", b["header"].get("resultCode"), b["header"].get("resultMsg"))
    body = b.get("body", {}); print("전체 건수:", body.get("totalCount"))
    items = (body.get("items") or {}).get("item") or []
    for it in items:
        print(" -", it.get("eventstartdate"), "~", it.get("eventenddate"), "|", it.get("title"), "|", (it.get("addr1") or "")[:30])
except Exception:
    print("응답(앞 300자):", re.sub(r"\s+", " ", t)[:300])

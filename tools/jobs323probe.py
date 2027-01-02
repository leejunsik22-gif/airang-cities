"""323 읽기 전용: 잡알리오(재정경제부 공공기관 채용정보) 1회 호출 — 대전 근무지 건수·항목 이름만 로그에. 키 출력 금지, 저장·커밋 없음."""
import os, json, urllib.request, urllib.parse, time, collections
KEY = os.environ.get("WEATHER_KEY", "")
B = "https://apis.data.go.kr/1051000/recruitment/list"
def get(p):
    q = urllib.parse.urlencode({**p, "serviceKey": KEY}, safe="%")
    err = ""
    for i in range(3):
        try:
            with urllib.request.urlopen(B + "?" + q, timeout=30) as r: b = r.read().decode("utf-8", "replace")
            try: return json.loads(b)
            except Exception: return {"_raw": (b[:300].replace(KEY, "***") if KEY else b[:300])}
        except Exception as e:
            err = str(e).replace(KEY, "***") if KEY else str(e); time.sleep(3 * (i + 1))
    return {"_err": err}
js = get({"pageNo": 1, "numOfRows": 100, "resultType": "json", "ongoingYn": "Y"})
res = js.get("result") if isinstance(js.get("result"), list) else (js.get("response", {}).get("body", {}).get("items") if isinstance(js.get("response"), dict) else None)
print("JOBS_TOP_KEYS", list(js.keys())[:10], "resultCode", js.get("resultCode"), js.get("resultMsg"), "totalCount", js.get("totalCount"), "err", js.get("_err") or js.get("_raw"))
if isinstance(res, list) and res:
    print("JOBS_ITEM_KEYS", sorted(res[0].keys()))
    rg = collections.Counter()
    for it in res:
        for k in ("workRgnNmLst", "workRgnLst", "workRgnNm"):
            if it.get(k): rg.update([x.strip() for x in str(it[k]).split(",")]); break
    print("JOBS_REGIONS_TOP", rg.most_common(12))
    dj = [it for it in res if "대전" in json.dumps(it, ensure_ascii=False)]
    print("JOBS_DAEJEON_IN_FIRST100", len(dj), [ (it.get("instNm"), it.get("recrutPbancTtl") or it.get("title"), it.get("pbancEndYmd")) for it in dj[:5]])

"""315 읽기 전용 대조(피트 보완): 기상청 공식 원본 — ① 단기예보 원본(구별 격자, 발표 시각별 TMN/TMX) ② 종관기상관측(ASOS) 일자료 대전(133) 최저·최고.
결과는 Actions 로그에만(파일 저장·커밋 없음). 키는 출력하지 않는다."""
import os, sys, json, urllib.request, urllib.parse, time
sys.path.insert(0, ".")
import weather as W   # 운영 수집기의 격자 표와 변환식을 그대로 씀
KEY = os.environ.get("WEATHER_KEY", "")
def get(url, p):
    q = urllib.parse.urlencode({**p, "serviceKey": KEY}, safe="%")
    for i in range(3):
        try:
            with urllib.request.urlopen(url + "?" + q, timeout=30) as r: b = r.read().decode("utf-8", "replace")
            try: return json.loads(b)
            except Exception: return {"_raw": b[:200].replace(KEY, "***") if KEY else b[:200]}
        except Exception as e:
            err = str(e).replace(KEY, "***") if KEY else str(e); time.sleep(3 * (i + 1))
    return {"_err": err}
FC = "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst"
GU = [("djdonggu", "대전동구"), ("djjunggu", "대전중구"), ("djseogu", "대전서구"), ("yuseong", "유성"), ("daedeok", "대덕")]
for k, city in GU:
    nx, ny = W.KMA_GRID[city]
    print("GRID", json.dumps({"gu": k, "city": city, "used": [nx, ny]}, ensure_ascii=False))
    for bd, bt in [("20261229", "0200"), ("20261229", "2300"), ("20261230", "0200"), ("20261230", "0500"), ("20261230", "1100")]:
        js = get(FC, {"pageNo": 1, "numOfRows": 1000, "dataType": "JSON", "base_date": bd, "base_time": bt, "nx": nx, "ny": ny})
        items = (((js.get("response") or {}).get("body") or {}).get("items") or {}).get("item") or []
        code = ((js.get("response") or {}).get("header") or {}).get("resultCode")
        ext = {}
        for it in items:
            if it.get("category") in ("TMN", "TMX"): ext.setdefault(it["fcstDate"], {})[it["category"]] = it["fcstValue"]
        print("FCST", json.dumps({"gu": k, "base": bd + " " + bt, "code": code, "n": len(items), "ext": ext, "err": js.get("_err") or js.get("_raw")}, ensure_ascii=False))
AS = "https://apis.data.go.kr/1360000/AsosDalyInfoService/getWthrDataList"
js = get(AS, {"pageNo": 1, "numOfRows": 10, "dataType": "JSON", "dataCd": "ASOS", "dateCd": "DAY", "startDt": "20261227", "endDt": "20261229", "stnIds": "133"})
items = (((js.get("response") or {}).get("body") or {}).get("items") or {}).get("item") or []
print("ASOS", json.dumps({"code": ((js.get("response") or {}).get("header") or {}), "rows": [{"tm": i.get("tm"), "stn": i.get("stnNm"), "minTa": i.get("minTa"), "minTaHrmt": i.get("minTaHrmt"), "maxTa": i.get("maxTa"), "maxTaHrmt": i.get("maxTaHrmt")} for i in items], "err": js.get("_err") or js.get("_raw")}, ensure_ascii=False))

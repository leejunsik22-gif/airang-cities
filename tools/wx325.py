"""325(2027-01-02 17시) 읽기 전용 대조: 오늘 기상청 단기예보 원본 vs 운영 main data/<구>/weather.json. 로그에만 출력, 키 출력 안 함."""
import os, sys, json, urllib.request, urllib.parse, time
sys.path.insert(0, "."); import weather as W
KEY = os.environ.get("WEATHER_KEY", "")
def get(url, p=None, t=30):
    q = ("?" + urllib.parse.urlencode({**p, "serviceKey": KEY}, safe="%")) if p else ""
    err = ""
    for i in range(3):
        try:
            with urllib.request.urlopen(url + q, timeout=t) as r: return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as e:
            err = (str(e).replace(KEY, "***") if KEY else str(e))[:120]; time.sleep(4 * (i + 1))
    return {"_err": err}
FC = "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst"
GU = [("djdonggu", "대전동구"), ("djjunggu", "대전중구"), ("djseogu", "대전서구"), ("yuseong", "유성"), ("daedeok", "대덕")]
for k, city in GU:
    prod = get(f"https://raw.githubusercontent.com/leejunsik22-gif/airang-cities/main/data/{k}/weather.json")
    p = {x: prod.get(x) for x in ("updated", "base", "base_time", "date", "lo", "hi", "tmn", "tmx", "pop", "sky", "pty", "desc") if x in prod}
    print("PROD", k, json.dumps(p if p else {"keys": list(prod)[:20]}, ensure_ascii=False)[:400])
    nx, ny = W.KMA_GRID[city]
    for bd, bt in [("20270102", "0500"), ("20270102", "1100"), ("20270102", "1400")]:
        js = get(FC, {"pageNo": 1, "numOfRows": 1000, "dataType": "JSON", "base_date": bd, "base_time": bt, "nx": nx, "ny": ny})
        items = (((js.get("response") or {}).get("body") or {}).get("items") or {}).get("item") or []
        ext, pop, pty = {}, {}, {}
        for it in items:
            d, c, v = it["fcstDate"], it["category"], it["fcstValue"]
            if c in ("TMN", "TMX"): ext.setdefault(d, {})[c] = v
            if c == "POP": pop[d] = max(pop.get(d, 0), int(v))
            if c == "PTY" and v != "0": pty.setdefault(d, set()).add(v)
        print("FCST", k, bd, bt, json.dumps({"n": len(items), "ext": ext, "popmax": pop, "pty": {d: sorted(s) for d, s in pty.items()}, "err": js.get("_err")}, ensure_ascii=False))

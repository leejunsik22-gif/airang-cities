"""259 읽기 전용: 외고 30→28 로 빠진 2곳의 나이스 값 확인."""
import json, os, urllib.parse, urllib.request
KEY = os.environ.get("NEIS_KEY", "")
old = json.load(open("review/yuseong/elite.json", encoding="utf-8")); new = json.load(open("output/elite.json", encoding="utf-8"))
gone = sorted({(s["n"], s["kind"]) for s in old["schools"]} - {(s["n"], s["kind"]) for s in new["schools"]})
print("빠진 곳", gone)
for n, k in gone:
    p = {"Type": "json", "pIndex": 1, "pSize": 5, "SCHUL_NM": n, "KEY": KEY}
    d = json.loads(urllib.request.urlopen("https://open.neis.go.kr/hub/schoolInfo?" + urllib.parse.urlencode(p), timeout=40).read())
    for r in (d["schoolInfo"][1]["row"] if "schoolInfo" in d else []):
        print("학교", json.dumps({x: r.get(x) for x in ("SCHUL_NM", "LCTN_SC_NM", "HS_SC_NM", "SPCLY_PURPS_HS_ORD_NM", "FOND_SC_NM")}, ensure_ascii=False))

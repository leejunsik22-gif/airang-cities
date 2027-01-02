#!/usr/bin/env python3
"""325(2027-01-02) 착한가격업소 자동변환 API 읽기 전용 확인 — 키 원문은 찍지 않는다. 결과 파일 안 만듦."""
import json, os, sys, time, urllib.parse, urllib.request
KEY = os.environ.get("WEATHER_KEY", "").strip()
if not KEY:
    print("키 없음"); sys.exit(1)
UA = {"User-Agent": "hyoforest-probe/325"}
def get(url, t=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=t) as r:
        return r.status, r.read()
# 1) 최신 파일 판(uddi) 찾기 — 공개 명세(키 필요 없음)
for i in range(3):
    try:
        st, b = get("https://infuser.odcloud.kr/oas/docs?namespace=15172358/v1")
        spec = json.loads(b); break
    except Exception as e:
        print("명세 실패", i+1, type(e).__name__, e); time.sleep(5)
else:
    sys.exit(2)
paths = [(p, v.get("get", {}).get("summary", "")) for p, v in spec.get("paths", {}).items()]
print("판 목록:", paths)
path = sorted(paths, key=lambda x: x[1])[-1][0]
# 2) 자료 받기 — 전국 전체를 쪽(1000줄)씩, 대전만 센다
dj = {}; total = None; page = 1; rows = 0; t0 = time.time()
while True:
    q = urllib.parse.urlencode({"page": page, "perPage": 1000, "returnType": "JSON", "serviceKey": KEY})
    url = "https://api.odcloud.kr/api" + path + "?" + q
    for i in range(3):
        try:
            st, b = get(url, 30); d = json.loads(b); break
        except Exception as e:
            msg = str(e).replace(KEY, "[키]")
            print(f"쪽{page} 실패 {i+1}:", type(e).__name__, msg[:120]); time.sleep(5)
    else:
        sys.exit(3)
    total = d.get("totalCount"); data = d.get("data", [])
    rows += len(data)
    for r in data:
        if "대전" in str(r.get("광역", "")):
            dj[r.get("기초", "?")] = dj.get(r.get("기초", "?"), 0) + 1
    if not data or rows >= (total or 0):
        break
    page += 1
print(f"전국 {total}건 중 받은 {rows}건, 쪽 {page}, {time.time()-t0:.1f}초")
print("대전 구별:", dj, "합", sum(dj.values()))

#!/usr/bin/env python3
"""311 읽기 전용 점검 — 병원 조회 지역 이름·코드가 실제로 맞는 결과를 주는지 건수와 주소 앞부분만 본다.
키·요청 주소는 출력하지 않는다. 자료는 저장하지 않는다."""
import os, re, json, time, urllib.parse, urllib.request
from collections import Counter
K = os.environ.get("WEATHER_KEY", "").strip()
HOURS = "https://apis.data.go.kr/B552657/HsptlAsembySearchService/getHsptlMdcncListInfoInqire"
ER = "https://apis.data.go.kr/B552657/ErmctInfoInqireService/getEgytListInfoInqire"
HIRA = "https://apis.data.go.kr/B551182/hospInfoServicev2/getHospBasisList"
def call(url, p):
    q = urllib.parse.urlencode(p)
    kk = K if "%" in K else urllib.parse.quote(K, safe="")
    for t in range(3):
        try:
            with urllib.request.urlopen(f"{url}?serviceKey={kk}&{q}", timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            err = type(e).__name__; time.sleep(3)
    return "ERR:" + err
def summ(txt, addr_tag):
    if txt.startswith("ERR:"): return txt
    m = re.search(r"<totalCount>(\d+)</totalCount>", txt); rc = re.search(r"<resultCode>([^<]*)</resultCode>", txt)
    addrs = re.findall(rf"<{addr_tag}>([^<]*)</{addr_tag}>", txt)
    pre = Counter(" ".join(a.split()[:2]) for a in addrs).most_common(4)
    return f"코드 {rc.group(1) if rc else '?'} · 전체 {m.group(1) if m else '?'}건 · 표본 주소 앞부분 {pre}"
def egen(q0, q1):
    p = {"Q0": q0, "pageNo": 1, "numOfRows": 100}
    if q1 is not None: p["Q1"] = q1
    return summ(call(HOURS, p), "dutyAddr")
def er(q0, q1):
    p = {"Q0": q0, "pageNo": 1, "numOfRows": 50}
    if q1 is not None: p["Q1"] = q1
    return summ(call(ER, p), "dutyAddr")
def hira(sido, sggu):
    p = {"sidoCd": sido, "pageNo": 1, "numOfRows": 100, "_type": "xml"}
    if sggu: p["sgguCd"] = sggu
    return summ(call(HIRA, p), "addr")
print("== A. 인천 2026-07 신설 구 (국립중앙의료원 병·의원 찾기 Q1)")
for q1 in ["제물포구", "영종구", "서해구", "검단구", "중구", "동구", "서구", "미추홀구"]:
    print(f"인천광역시 / {q1}: {egen('인천광역시', q1)}"); time.sleep(0.5)
print("== B. 광주 (전남광주통합특별시 vs 광주광역시)")
for q0 in ["전남광주통합특별시", "광주광역시"]:
    for q1 in ["동구", "서구", "남구", "북구", "광산구"]:
        print(f"{q0} / {q1}: {egen(q0, q1)}"); time.sleep(0.5)
for q1 in ["동구", "광산구"]:
    print(f"[응급] 전남광주통합특별시 / {q1}: {er('전남광주통합특별시', q1)}")
print("== C. 세종 (Q1 넣는 방법)")
for q1 in [None, "", "세종특별자치시", "세종시"]:
    print(f"세종특별자치시 / Q1={q1!r}: {egen('세종특별자치시', q1)}"); time.sleep(0.5)
print(f"[응급] 세종특별자치시 / Q1 없음: {er('세종특별자치시', None)}")
print("== D. 심평원 병원 기본목록 (sidoCd/sgguCd)")
for s, g in [("360000", "360801"), ("360000", "360802"), ("360000", "360803"), ("360000", "360804"), ("360000", "360805"),
             ("240000", "240001"), ("220000", "220009"), ("220000", "220010"), ("220000", "220011"), ("220000", "220012"),
             ("410000", "410000"), ("410000", "")]:
    print(f"심평원 {s}/{g or '(구 없음)'}: {hira(s, g)}"); time.sleep(0.5)

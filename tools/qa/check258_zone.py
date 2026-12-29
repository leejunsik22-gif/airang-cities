"""258 읽기 전용: 나이스 학원 자료의 행정구역 이름(ADMST_ZONE_NM)별 건수 확인 — 청주·인천. 시험 가지 전용."""
import json, os, urllib.parse, urllib.request, collections
KEY = os.environ.get("NEIS_KEY", "")
def tot(office, zone):
    p = {"Type": "json", "pIndex": 1, "pSize": 1, "ATPT_OFCDC_SC_CODE": office, "KEY": KEY}
    if zone: p["ADMST_ZONE_NM"] = zone
    d = json.loads(urllib.request.urlopen("https://open.neis.go.kr/hub/acaInsTiInfo?" + urllib.parse.urlencode(p), timeout=40).read())
    return d["acaInsTiInfo"][0]["head"][0]["list_total_count"] if "acaInsTiInfo" in d else d.get("RESULT")
for office, zones in {} if os.environ.get("ZONE_ONLY") else {"M10": ["청주시", "청주시 상당구", "상당구", "서원구", "흥덕구", "청원구", "충주시"],
                      "E10": ["중구", "동구", "서구", "제물포구", "영종구", "서해구", "검단구", "미추홀구", "옹진군", "강화군"]}.items():
    for z in zones: print(office, z, tot(office, z))
# 전체 목록에서 zone 이름 분포(시·도별 1000건씩 최대 20쪽)
for office in (os.environ.get("ZONE_ONLY","").split(",") if os.environ.get("ZONE_ONLY") else ("M10", "E10")):
    c = collections.Counter(); page = 1
    while page <= 20:
        p = {"Type": "json", "pIndex": page, "pSize": 1000, "ATPT_OFCDC_SC_CODE": office, "KEY": KEY}
        d = json.loads(urllib.request.urlopen("https://open.neis.go.kr/hub/acaInsTiInfo?" + urllib.parse.urlencode(p), timeout=60).read())
        if "acaInsTiInfo" not in d: break
        rows = d["acaInsTiInfo"][1]["row"]
        for r in rows:
            if r.get("REG_STTUS_NM") == "개원": c[(r.get("ADMST_ZONE_NM"), (r.get("FA_RDNMA") or "").split()[1:3].__str__())] += 1
        if len(rows) < 1000: break
        page += 1
    zc = collections.Counter()
    for (z, a), n in c.items(): zc[z] += n
    print(office, "개원 zone 분포", dict(zc))
    if office == "E10":
        for (z, a), n in sorted(c.items(), key=lambda x: -x[1]):
            if z in ("중구", "동구", "서구", "제물포구", "영종구", "서해구", "검단구"): print("  ", z, a, n)

# 258d: 교육청 코드 확인(학교 기본정보 1건씩)
for office in (os.environ.get("ZONE_ONLY","").split(",") if os.environ.get("ZONE_ONLY") else []):
    p = {"Type": "json", "pIndex": 1, "pSize": 1, "ATPT_OFCDC_SC_CODE": office, "KEY": KEY}
    d = json.loads(urllib.request.urlopen("https://open.neis.go.kr/hub/schoolInfo?" + urllib.parse.urlencode(p), timeout=40).read())
    r = d["schoolInfo"][1]["row"][0] if "schoolInfo" in d else {}
    print("교육청확인", office, r.get("ATPT_OFCDC_SC_NM"), r.get("LCTN_SC_NM"), d["schoolInfo"][0]["head"][0]["list_total_count"] if "schoolInfo" in d else d.get("RESULT"))

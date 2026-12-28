# 308 읽기 전용 집계 — 키·주소는 출력하지 않는다
import os, json, urllib.request, urllib.parse, collections
K = os.environ.get("WEATHER_KEY", "")
B = "https://apis.data.go.kr/B551014"
def get(path, extra, page, n=500):
    q = {"serviceKey": K, "pageNo": page, "numOfRows": n, "resultType": "json"}; q.update(extra)
    with urllib.request.urlopen(B + path + "?" + urllib.parse.urlencode(q), timeout=40) as r:
        b = json.loads(r.read().decode("utf-8"))["response"]["body"]
    it = (b.get("items") or {}).get("item") or []
    return (it if isinstance(it, list) else [it]), int(b.get("totalCount") or 0)
def all_items(path, extra, n=500):
    import time
    out, p = [], 1
    while True:
        for t in range(3):
            try: it, tot = get(path, extra, p, n); break
            except Exception as e: print("재시도", p, type(e).__name__); time.sleep(3)
        else: return out, -1
        out += it
        if not it or len(out) >= tot or p > 60: return out, tot
        p += 1
A, ta = all_items("/SRVC_SFMS_FACIL_INFO/TODZ_SFMS_FACIL_INFO", {"fmng_cp_nm": "대전광역시"})
print("상세정보 전체", ta, "받음", len(A))
print("구별", collections.Counter(x.get("addr_cpb_nm") for x in A).most_common())
print("종류 상위", collections.Counter(x.get("ftype_nm") for x in A).most_common(40))
print("운영주체", collections.Counter(x.get("fmng_type_gb_nm") for x in A).most_common())
print("상태코드", collections.Counter(x.get("faci_stat_cd") for x in A).most_common())
KEY = ("수영", "체육관", "체육센터", "국민체육")
C = [x for x in A if any(k in (x.get("ftype_nm","") + x.get("faci_nm","")) for k in KEY)]
print("센터 후보", len(C), collections.Counter(x.get("addr_cpb_nm") for x in C).most_common())
for x in C[:0]: print("  ", x.get("addr_cpb_nm"), "|", x.get("ftype_nm"), "|", x.get("faci_nm"), "|", x.get("fmng_type_gb_nm"), "|", "주소있음" if x.get("faci_road_addr") else "주소없음")
N, tn = all_items("/SRVC_API_SFMS_FACI/TODZ_API_SFMS_FACI", {"cp_nm": "대전광역시"}, 100)
P = [x for x in N if x.get("faci_gb_nm") == "공공"]
print("전국체육시설 대전", tn, "받음", len(N), "구분", collections.Counter(x.get("faci_gb_nm") for x in N).most_common())
print("공공 중 전화있음", sum(1 for x in P if x.get("faci_tel_no")), "/", len(P), "상태", collections.Counter(x.get("faci_stat_nm") for x in P).most_common())
PC = [x for x in P if any(k in (x.get("ftype_nm","") + x.get("faci_nm","")) for k in KEY)]
print("공공 센터 후보", len(PC), "전화있음", sum(1 for x in PC if x.get("faci_tel_no")), "기준일 범위", min((x.get("base_ymd") or "9") for x in PC) if PC else "-", max((x.get("base_ymd") or "0") for x in PC) if PC else "-")
KEEP=("faci_nm","ftype_nm","fcob_nm","addr_cpb_nm","cpb_nm","faci_road_addr","faci_addr","faci_tel_no","faci_stat_nm","faci_stat_cd","base_ymd","updt_dt","reg_dt","faci_cd","fmng_type_gb_nm","del_yn")
for x in C: print("RECA", json.dumps({k:x.get(k) for k in KEEP if x.get(k) not in (None,"")}, ensure_ascii=False))
for x in PC: print("RECB", json.dumps({k:x.get(k) for k in KEEP if x.get(k) not in (None,"")}, ensure_ascii=False))

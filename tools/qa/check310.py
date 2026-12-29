"""310 읽기 전용 대조(대구 9개 구·군 비공개 수집본 staging/ ↔ 공식 원문). 시험 가지 daegu-staging-310 전용 — main 에 넣지 않는다.
구별: 학교 2 · 학원 2 · 급식 1(학교 1·날짜 1) — 나이스 원문 재조회(옮겨 적기 확인)
      병원 2 — 수집 출처(국립중앙의료원)와 다른 기관인 심평원(HIRA) 목록에서 이름으로 찾아 주소·전화 대조
data/ 는 읽지도 쓰지도 않음. 키는 출력하지 않음(hospitals.get 사용: 오류 문구에 키·본문 안 실림)."""
import json, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, ".")
import hospitals   # get() — 키 보호 호출(292)
NEIS_KEY = os.environ.get("NEIS_KEY", "").strip()
_R = json.load(open("regions/daegu.json", encoding="utf-8"))
def _walk(o):
    if isinstance(o, dict):
        if "dir" in o and "hira_sgg" in o and str(o["hira_sgg"]).isdigit(): yield o
        for v in o.values(): yield from _walk(v)
    elif isinstance(o, list):
        for v in o: yield from _walk(v)
SGG = {o["dir"]: o["hira_sgg"] for o in _walk(_R)}   # 심평원 시군구 코드는 regions/daegu.json(확인) 값을 그대로 씀
DIRS = [(c, d, SGG.get(d, "")) for c, d in [("대구중구", "dgjunggu"), ("대구동구", "dgdonggu"), ("대구서구", "dgseogu"), ("대구남구", "dgnamgu"),
        ("대구북구", "dgbukgu"), ("수성", "suseong"), ("달서", "dalseo"), ("달성", "dalseong"), ("군위", "gunwi")]]
HIRA = hospitals.HIRA
print("시작", time.strftime("%H:%M:%S"), flush=True)


def neis(api, params):
    p = {"Type": "json", "pIndex": 1, "pSize": 5, "ATPT_OFCDC_SC_CODE": "D10", **params}
    if NEIS_KEY: p["KEY"] = NEIS_KEY
    url = f"https://open.neis.go.kr/hub/{api}?" + urllib.parse.urlencode(p)
    for i in range(2):
        try:
            with urllib.request.urlopen(url, timeout=20) as r: d = json.loads(r.read().decode("utf-8"))
            return d[api][1]["row"] if api in d else []
        except Exception as e:
            print("  나이스 응답 없음", api, type(e).__name__, flush=True); time.sleep(2)
    return None


def hira_get(params):   # 심평원: 키 보호 opener(hospitals._NO_REDIRECT)·키 인코딩(hospitals.kq) 그대로, 시간 제한만 짧게(25초·2번)
    q = "ServiceKey=" + hospitals.kq() + "&" + urllib.parse.urlencode(params)
    for i in range(2):
        try:
            with hospitals._NO_REDIRECT.open(urllib.request.Request(HIRA + "?" + q, headers={"User-Agent": "airang/1.0"}), timeout=25) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            last = type(e).__name__; time.sleep(3)
    raise RuntimeError(last)


def nz(s): return re.sub(r"[\s\(\)·,\-]", "", str(s or ""))
def tel(s): return re.sub(r"\D", "", str(s or ""))
def road(a):  # '중앙대로 359' 처럼 도로명+번호만
    m = re.search(r"([가-힣0-9]+(?:로|길)(?:\s?\d+(?:번?길)?)?\s?\d+(?:-\d+)?)", str(a or "")); return nz(m.group(1)) if m else nz(a)[:12]


res = {"schools": [], "academies": [], "meals": [], "hospitals": []}
for city, d, sgg in DIRS:
    base = f"staging/{d}"
    L = json.load(open(f"{base}/latest.json", encoding="utf-8"))
    A = json.load(open(f"{base}/academies.json", encoding="utf-8"))["academies"]
    M = json.load(open(f"{base}/meals.json", encoding="utf-8"))["schools"]
    H = json.load(open(f"{base}/hospitals.json", encoding="utf-8"))
    sch = L["schools"]
    for s in [sch[0], sch[len(sch) // 2]]:
        rows = neis("schoolInfo", {"SD_SCHUL_CODE": s["code"]})
        o = (rows or [{}])[0]
        ok = rows is not None and nz(o.get("SCHUL_NM")) == nz(s["name"]) and road(o.get("ORG_RDNMA")) == road(s["address"])
        res["schools"].append({"gu": city, "code": s["code"], "ours": [s["name"], s["address"]], "official": [o.get("SCHUL_NM"), o.get("ORG_RDNMA")], "match": ok if rows else None})
        time.sleep(0.3)
    for a in [A[0], A[len(A) // 2]]:
        rows = neis("acaInsTiInfo", {"ACA_ASNUM": a["id"]})
        rows = [r for r in (rows or []) if str(r.get("ACA_ASNUM")) == str(a["id"])]
        o = (rows or [{}])[0]
        ok = bool(rows) and nz(o.get("ACA_NM")) == nz(a["n"]) and road(o.get("FA_RDNMA")) == road(a["a"]) and (not a.get("tel") or tel(o.get("FA_TELNO")) == tel(a["tel"])) and o.get("REG_STTUS_NM") == "개원"
        res["academies"].append({"gu": city, "id": a["id"], "ours": [a["n"], a["a"], a.get("tel")], "official": [o.get("ACA_NM"), o.get("FA_RDNMA"), o.get("FA_TELNO"), o.get("REG_STTUS_NM")], "match": ok if rows else None})
        time.sleep(0.3)
    code = sorted(M)[0]; day = M[code][0]
    rows = neis("mealServiceDietInfo", {"SD_SCHUL_CODE": code, "MLSV_YMD": day[0].replace("-", "")})
    off = [re.sub(r"\s*\([\d\.]+\)", "", x).strip() for r in (rows or []) if r.get("MMEAL_SC_NM") == day[1] for x in r.get("DDISH_NM", "").split("<br/>")]
    ours = [m[0] for m in day[2]]
    res["meals"].append({"gu": city, "code": code, "date": day[0], "ours_n": len(ours), "official_n": len(off), "match": [nz(x) for x in ours] == [nz(x) for x in off] if rows else None, "diff": [x for x in ours if nz(x) not in map(nz, off)][:5]})
    print(city, "학교·학원·급식 끝", time.strftime("%H:%M:%S"), flush=True)
    pool = H.get("hospitals", [])[:1] + [c for c in H.get("clinics", []) if "소아청소년과" in (c.get("d") or [])][:1]
    pool += [c for c in H.get("clinics", []) if c not in pool][: max(0, 2 - len(pool))]
    for h in pool[:2]:
        params = {"yadmNm": h["n"], "sidoCd": "230000"}
        if sgg: params["sgguCd"] = sgg
        try:
            txt = hira_get(dict(params, pageNo=1, numOfRows=20, _type="json"))
            items = ((json.loads(txt).get("response", {}).get("body", {}) or {}).get("items") or {}).get("item") or []
            items = [items] if isinstance(items, dict) else items
            err = ""
        except Exception as e:
            items, err = [], type(e).__name__
        hit = [i for i in items if nz(i.get("yadmNm")) == nz(h["n"])]
        o = (hit or [{}])[0]
        ra, rt = road(o.get("addr")) == road(h["a"]), tel(o.get("telno")) == tel(h["t"])
        res["hospitals"].append({"gu": city, "id": h["id"], "ours": [h["n"], h["a"], h["t"]], "official": [o.get("yadmNm"), o.get("addr"), o.get("telno")], "addr_match": ra if hit else None, "tel_match": rt if hit else None, "found": bool(hit), "err": err})
        print("  병원", h["n"], "찾음" if hit else ("오류 " + err if err else "못 찾음"), flush=True)
        time.sleep(0.5)
for k, v in res.items():
    for x in v: print(k.upper(), json.dumps(x, ensure_ascii=False))
summ = {k: {"n": len(v), "ok": sum(1 for x in v if x.get("match") is True or (x.get("addr_match") and x.get("tel_match"))), "no_answer": sum(1 for x in v if x.get("match") is None and not x.get("found", True))} for k, v in res.items()}
print("SUMMARY", json.dumps(summ, ensure_ascii=False))
json.dump(res, open("check310_result.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

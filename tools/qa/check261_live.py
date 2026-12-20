"""261 읽기 전용: 운영 중 급식·병원 자료(main data/) ↔ 공식 원문 표본 대조. data/ 는 읽기만, 결과는 실행 기록에만.
급식: 구마다 1개교·1일(나이스 mealServiceDietInfo) — 메뉴 이름·알레르기 번호 순서
병원: 구마다 의원 2·병원 1·응급실 1(국립중앙의료원 getHsptlBassInfoInqire, 기관 ID) — 이름·전화·진료시간(월~일·공휴일)"""
import json, os, random, re, time, urllib.parse, urllib.request
random.seed(261)
NK, WK = os.environ.get("NEIS_KEY", ""), os.environ.get("WEATHER_KEY", "")
GU = ["djdonggu", "djjunggu", "djseogu", "yuseong", "daedeok"]
def get(url, p):
    for i in range(3):
        try:
            with urllib.request.urlopen(url + "?" + urllib.parse.urlencode(p), timeout=40) as r: return r.read().decode("utf-8")
        except Exception as e: err = str(e)[:80]; time.sleep(3)
    return "ERR " + err
out = {"meals": [], "hosp": []}
norm = lambda s: re.sub(r"\s+", "", s or "")
for g in GU:
    m = json.load(open(f"data/{g}/meals.json", encoding="utf-8"))
    code = random.choice(sorted(m["schools"])); day = m["schools"][code][0]
    t = get("https://open.neis.go.kr/hub/mealServiceDietInfo", {"Type": "json", "KEY": NK, "ATPT_OFCDC_SC_CODE": "G10", "SD_SCHUL_CODE": code, "MLSV_YMD": day[0].replace("-", "")})
    rows = json.loads(t).get("mealServiceDietInfo", [{}, {"row": []}])[1]["row"] if not t.startswith("ERR") else []
    r = [x for x in rows if x.get("MMEAL_SC_NM") == day[1]]
    if not r: out["meals"].append({"gu": g, "code": code, "date": day[0], "result": "원문 없음", "raw": t[:120]}); continue
    items = r[0]["DDISH_NM"].split("<br/>")
    off = [(re.sub(r"\s*\(([\d\.]+)\)\s*$", "", x).strip(), (re.search(r"\(([\d\.]+)\)\s*$", x) or [None, ""])[1]) for x in items]
    ours = [(a, b) for a, b in day[2]]
    out["meals"].append({"gu": g, "school": r[0]["SCHUL_NM"], "date": day[0], "kind": day[1], "menu_same": [norm(a) for a, _ in ours] == [norm(a) for a, _ in off], "allergy_same": [b for _, b in ours] == [b for _, b in off], "n": [len(ours), len(off)]})
for g in GU:
    h = json.load(open(f"data/{g}/hospitals.json", encoding="utf-8"))
    pick = [("의원", x) for x in random.sample([c for c in h["clinics"] if c.get("id")], 2)] + [("병원", x) for x in random.sample([c for c in h.get("hospitals", []) if c.get("id")], min(1, len(h.get("hospitals", []))))] + [("응급실", x) for x in [c for c in h.get("er", []) if c.get("id")][:1]]
    for kind, c in pick:
        # 261 v02: 기관 기본정보 조회(getHsptlBassInfoInqire)는 우리 키로 403 → 수집기와 같은 목록 조회에 이름(QN)을 넣고 기관 ID로 고름
        t = get("https://apis.data.go.kr/B552657/HsptlAsembySearchService/getHsptlMdcncListInfoInqire", {"serviceKey": WK, "Q0": "대전광역시", "QN": c["n"], "numOfRows": 50, "pageNo": 1, "_type": "json"})
        try:
            it = json.loads(t)["response"]["body"]["items"]["item"]; it = it if isinstance(it, list) else [it]
            it = [x for x in it if x.get("hpid") == c["id"]][0]
        except Exception: out["hosp"].append({"gu": g, "kind": kind, "id": c["id"], "n": c.get("n"), "result": "원문 없음", "raw": t[:100]}); continue
        hh = ["".join([str(it.get(f"dutyTime{i}s", "") or ""), str(it.get(f"dutyTime{i}c", "") or "")]) if it.get(f"dutyTime{i}s") and it.get(f"dutyTime{i}c") else "" for i in range(1, 9)]
        out["hosp"].append({"gu": g, "kind": kind, "id": c["id"], "n": c.get("n"), "name_same": norm(c.get("n")) == norm(it.get("dutyName")), "tel_same": re.sub(r"\D", "", c.get("t") or "") == re.sub(r"\D", "", it.get("dutyTel1") or ""), "hours_same": (c.get("h") or [""] * 8) == hh, "tel": [c.get("t"), it.get("dutyTel1")], "hours": [c.get("h"), hh] if (c.get("h") or [""] * 8) != hh else None})
        time.sleep(0.3)
print("RESULT_JSON " + json.dumps(out, ensure_ascii=False))

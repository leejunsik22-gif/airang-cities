"""257 읽기 전용 대조(대구 비공개 수집본 ↔ 나이스 원문). 시험 가지 daegu-staging-257 전용 — main 에 넣지 않는다.
① 학원 표본 20곳 + 군위 14곳: 학원지정번호로 1곳씩 조회(키 없이)
② 군위 반대 방향: 공식 목록(군위군 전체, 등록상태 무관) → 우리 목록에 없는 곳 찾기 (NEIS_KEY 있으면 사용, 없으면 키 없이 5건까지만)
③ 학교 3곳(학교 기본정보) ④ 급식 8건(구별 1개교·1일)
data/ 는 읽지도 쓰지도 않음, 결과는 작업 산출물(artifact)로만."""
import json, os, time, urllib.parse, urllib.request
ids = json.load(open("tools/qa/check257_ids.json", encoding="utf-8"))
KEY = os.environ.get("NEIS_KEY", "")
def call(api, params, key=False, size=5, page=1):
    p = {"Type": "json", "pIndex": page, "pSize": size, **params}
    if key and KEY: p["KEY"] = KEY
    url = f"https://open.neis.go.kr/hub/{api}?" + urllib.parse.urlencode(p)
    for i in range(3):
        try:
            with urllib.request.urlopen(url, timeout=40) as r: d = json.loads(r.read().decode("utf-8"))
            if api in d: return d[api][1]["row"], d[api][0]["head"][0]["list_total_count"], ""
            return [], 0, d.get("RESULT", {}).get("CODE", "") + " " + d.get("RESULT", {}).get("MESSAGE", "")
        except Exception as e:
            err = str(e)[:120]; time.sleep(3)
    return [], 0, err
out = {"fetched_at": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()) + "Z", "key_used_for_list": bool(KEY)}
F = ["ACA_ASNUM", "ACA_NM", "REG_STTUS_NM", "FA_RDNMA", "FA_RDNDA", "FA_TELNO", "ADMST_ZONE_NM", "LOAD_DTM"]
aca = {}
for x in ids["aca_sample"] + ids["gunwi_all"]:
    rows, _, err = call("acaInsTiInfo", {"ATPT_OFCDC_SC_CODE": "D10", "ACA_ASNUM": x["id"]})
    rows = [r for r in rows if str(r.get("ACA_ASNUM")) == str(x["id"])]
    aca[x["id"]] = {"ours": x, "official": [{k: r.get(k) for k in F} for r in rows[:1]], "err": err}
    print("학원", x["id"], json.dumps(aca[x["id"]]["official"], ensure_ascii=False)[:220], err); time.sleep(0.4)
out["academies"] = aca
lst, page = [], 1
while True:
    rows, total, err = call("acaInsTiInfo", {"ATPT_OFCDC_SC_CODE": "D10", "ADMST_ZONE_NM": "군위군"}, key=True, size=100 if KEY else 5, page=page)
    lst += [{k: r.get(k) for k in F} for r in rows]
    if err or not KEY or len(lst) >= total or not rows: break
    page += 1
out["gunwi_official_list"] = {"total": total, "rows": lst, "err": err}
print("군위 공식 목록", total, "건 받음", len(lst), err)
sch = {}
for s in ids["schools"]:
    rows, _, err = call("schoolInfo", {"ATPT_OFCDC_SC_CODE": "D10", "SD_SCHUL_CODE": s["code"]})
    sch[s["code"]] = {"ours": s, "official": [{k: r.get(k) for k in ("SCHUL_NM", "SCHUL_KND_SC_NM", "ORG_RDNMA", "LCTN_SC_NM")} for r in rows[:1]], "err": err}
    print("학교", s["code"], json.dumps(sch[s["code"]]["official"], ensure_ascii=False), err)
out["schools"] = sch
ml = {}
for m in ids["meals"]:
    rows, _, err = call("mealServiceDietInfo", {"ATPT_OFCDC_SC_CODE": "D10", "SD_SCHUL_CODE": m["code"], "MLSV_YMD": m["date"].replace("-", "")})
    ml[m["code"]] = {"ours": m, "official": [{k: r.get(k) for k in ("SCHUL_NM", "MMEAL_SC_NM", "MLSV_YMD", "DDISH_NM", "CAL_INFO")} for r in rows], "err": err}
    print("급식", m["code"], json.dumps(ml[m["code"]]["official"], ensure_ascii=False)[:300], err)
out["meals"] = ml
json.dump(out, open("check257_result.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("RESULT_JSON " + json.dumps(out, ensure_ascii=False))

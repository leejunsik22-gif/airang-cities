#!/usr/bin/env python3
"""205(2026-12-12 대표 지시 "울산·광주 지역 코드 다시 확인"): 읽기 전용 지역 코드 실호출 점검.
각 공공 API 에 설정된 코드(그리고 광주는 옛 코드)로 1페이지만 물어 '몇 건이 나오는지'만 기록한다.
자료를 저장·공개하지 않는다. 키는 출력하지 않는다. 결과: logs/code_probe_205.json
"""
import json, os, re, sys, urllib.parse, urllib.request, urllib.error, ssl
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K = {n: os.environ.get(n, "").strip() for n in ["NEIS_KEY", "KINDER_KEY", "LIB_KEY", "KOPIS_KEY", "TOUR_KEY", "WEATHER_KEY", "CULTURE_KEY"]}
SECRETS = [v for v in K.values() if v]


def clean(s):
    s = str(s)
    for v in SECRETS:
        s = s.replace(v, "***").replace(urllib.parse.quote(v, safe=""), "***")
    return s[:300]


def get(url, timeout=40):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "airang/1.0"})
        with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try: body = e.read().decode("utf-8", "replace")[:200]
        except Exception: body = ""
        return "ERR " + clean(f"{e.code} {body}")
    except Exception as e:
        return "ERR " + clean(e)


def dg(key):
    k = K.get(key, "")
    return k if "%" in k else urllib.parse.quote(k, safe="")


def total(txt):
    m = re.search(r'"totalCount"\s*:\s*"?(\d+)', txt) or re.search(r"<totalCount>(\d+)</totalCount>", txt)
    return int(m.group(1)) if m else None


def probe(region_file):
    r = json.load(open(os.path.join(ROOT, "regions", region_file), encoding="utf-8"))
    S = r["sido"]; out = {"sido": S["full"], "cities": {}}
    old = {"gwangju": {"sido_full_old": "광주광역시", "hira_old": "240000", "kinder_old": "29", "kopis_old": "29", "lib_old": "24", "ldong_old": "29"}}.get(region_file[:-5], {})
    t0 = date.today(); t1 = t0 + timedelta(days=60)
    # 대기질: 시·도 측정소 목록
    air = get("http://apis.data.go.kr/B552584/ArpltnInforInqireSvc/getCtprvnRltmMesureDnsty?serviceKey=" + dg("WEATHER_KEY") + "&returnType=json&numOfRows=200&pageNo=1&ver=1.0&sidoName=" + urllib.parse.quote(S["air"]))
    stations = re.findall(r'"stationName"\s*:\s*"([^"]+)"', air)
    out["air_stations"] = stations; out["air_raw"] = None if stations else clean(air[:200])
    # 도서관 표준데이터: 시·도 이름 두 가지
    for nm in [S["full"]] + ([old["sido_full_old"]] if old else []):
        t = get("http://api.data.go.kr/openapi/tn_pubr_public_lbrry_api?serviceKey=" + dg("WEATHER_KEY") + "&type=json&pageNo=1&numOfRows=1&ctprvnNm=" + urllib.parse.quote(nm))
        out.setdefault("lib_std", {})[nm] = total(t) if total(t) is not None else clean(t[:160])
    for name, c in r["cities"].items():
        g = list(c["gus"].values())[0]; res = {}
        sg = str(g)
        # 심평원 병원(시·군·구 코드 신/구)
        for lab, sido_cd, sggu in [("신", S["hira"], c["hira_sgg"])] + ([("구", old["hira_old"], "2400" + c["hira_sgg"][-2:])] if old else []):
            t = get("https://apis.data.go.kr/B551182/hospInfoServicev2/getHospBasisList?ServiceKey=" + dg("WEATHER_KEY") + f"&pageNo=1&numOfRows=1&_type=json&sidoCd={sido_cd}&sgguCd={sggu}")
            res[f"hira_{lab}({sggu})"] = total(t) if total(t) is not None else clean(t[:160])
        # E-Gen 병원 찾기(시·도 이름 두 가지)
        for nm in [S["full"]] + ([old["sido_full_old"]] if old else []):
            t = get("https://apis.data.go.kr/B552657/HsptlAsembySearchService/getHsptlMdcncListInfoInqire?ServiceKey=" + dg("WEATHER_KEY") + "&pageNo=1&numOfRows=1&" + urllib.parse.urlencode({"Q0": nm, "Q1": c["egen_q1"]}))
            res[f"egen({nm})"] = total(t) if total(t) is not None else clean(t[:160])
        # 유치원알리미(시·도/시·군·구 코드 신/구)
        for lab, sd, sgc in [("신", S["kinder"], c["kinder_sgg"])] + ([("구", old["kinder_old"], old["kinder_old"] + c["kinder_sgg"][2:])] if old else []):
            t = get("https://e-childschoolinfo.moe.go.kr/api/notice/basicInfo2.do?" + urllib.parse.urlencode({"key": K["KINDER_KEY"], "sidoCode": sd, "sggCode": sgc, "pageCnt": 1000, "currentPage": 1}))
            n = len(re.findall(r'"kindername"', t, re.I))
            st = re.search(r'"status"\s*:\s*"([^"]*)"', t)
            res[f"kinder_{lab}({sgc})"] = f"{n}곳 status={st.group(1) if st else '?'}" if t.startswith("{") else clean(t[:160])
        # 정보나루 도서관 검색(지역 코드 신/구)
        for lab, reg, dtl in [("신", S["lib"], list(c["lib"].values())[0])] + ([("구", old["lib_old"], list(c["lib"].values())[0])] if old else []):
            t = get("https://data4library.kr/api/libSrch?" + urllib.parse.urlencode({"authKey": K["LIB_KEY"], "region": reg, "dtl_region": dtl, "pageNo": 1, "pageSize": 1, "format": "json"}))
            m = re.search(r'"numFound"\s*:\s*(\d+)', t)
            res[f"lib4_{lab}({dtl})"] = int(m.group(1)) if m else clean(t[:160])
        # KOPIS 공연(시·도/시·군·구 코드 신/구)
        for lab, sd, sub in [("신", S["kopis"], c["kopis"])] + ([("구", old["kopis_old"], None)] if old else []):
            q = {"service": K["KOPIS_KEY"], "stdate": t0.strftime("%Y%m%d"), "eddate": t1.strftime("%Y%m%d"), "cpage": 1, "rows": 100, "signgucode": sd}
            if sub: q["signgucodesub"] = sub
            t = get("https://www.kopis.or.kr/openApi/restful/pblprfr?" + urllib.parse.urlencode(q))
            res[f"kopis_{lab}({sd}/{sub or '-'})"] = len(re.findall(r"<db>", t)) if "<dbs" in t else clean(t[:160])
        # 관광공사 행사(법정동 코드 신/구 + 옛 areaCode)
        ld = c.get("tour_ldong") or [None, None]
        for lab, rg in [("신", ld[0])] + ([("구", old["ldong_old"])] if old else []):
            t = get("https://apis.data.go.kr/B551011/KorService2/searchFestival2?serviceKey=" + dg("TOUR_KEY" if K["TOUR_KEY"] else "WEATHER_KEY") + f"&MobileOS=ETC&MobileApp=hyoforest&_type=json&numOfRows=1&pageNo=1&eventStartDate={(t0 - timedelta(days=90)).strftime('%Y%m%d')}&lDongRegnCd={rg}&lDongSignguCd={ld[1]}")
            res[f"tour_ldong_{lab}({rg}-{ld[1]})"] = total(t) if total(t) is not None else clean(t[:160])
        # 날씨 격자: 단기예보가 응답하는지(좌표 정확도는 별도 변환식 대조)
        nx, ny = c["grid"]
        bd = (t0 - timedelta(days=1)).strftime("%Y%m%d")
        t = get("http://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst?serviceKey=" + dg("WEATHER_KEY") + f"&pageNo=1&numOfRows=1&dataType=JSON&base_date={bd}&base_time=2300&nx={nx}&ny={ny}")
        res[f"grid({nx},{ny})"] = total(t) if total(t) is not None else clean(t[:160])
        res["air_station_in_list"] = c.get("air_station", "").split("(")[0] in stations
        out["cities"][name] = res
    return out


if __name__ == "__main__":
    result = {"checked": date.today().isoformat(), "note": "읽기 전용 실호출 — 건수만 기록, 자료 저장 없음", "regions": {}}
    for f in sys.argv[1:] or ["ulsan.json", "gwangju.json"]:
        result["regions"][f] = probe(f)
        print(json.dumps(result["regions"][f], ensure_ascii=False, indent=1)[:6000])
    os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
    json.dump(result, open(os.path.join(ROOT, "logs", "code_probe_205.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

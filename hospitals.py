"""동네 병원 (아이랑 7개 도시 같은 파일, CITY 로 도시를 고른다) — 의원 / 병원·종합병원 / 응급실 목록을 모은다 (공공데이터포털).

쓰는 서비스 (공공데이터포털 '활용신청', 인증키는 WEATHER_KEY 와 같은 것):
  1) 국립중앙의료원_전국 병·의원 찾기 서비스        → 종류·주소·전화·위치·진료시간·응급실 운영 여부 (기본)
  2) 국립중앙의료원_전국 응급의료기관 정보 조회 서비스 → 응급실 등급·응급실 직통 전화 (있으면 더 정확)
  (심평원 병원정보서비스 함수 hira() 는 나중에 쓸 수 있게 남겨 둠)
진료과 코드는 7개 도시 실제 데이터로 확인해 고정(NMC_DEPT). 실행할 때마다 이름과 맞는지 기록에 남긴다.

개인정보는 모으지 않는다. 병원 이름·종류·진료과·주소·대표 전화·위치·진료시간(공개 정보)만.
출처: 공공누리 제1유형(출처표시) — 앱 화면 아래에 출처를 적는다.
하루에 부르는 횟수가 많지 않게(구 3개 × 종류·과 몇 개) 일주일에 한 번 돌린다.
"""
import json
import os
import re
import time
import urllib.parse
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timedelta, timezone

import netguard   # 319: 연결 지킴이(요청 제한 시간·전체 시간 예산·연속 연결 장애 시 미시도·결과 기록)

KST = timezone(timedelta(hours=9))
CITY = os.environ.get("CITY", "용인").strip()
GUARD = netguard.Guard(budget_s=420, req_timeout=20, streak=3)   # 319: 워크플로가 COLLECT_BUDGET_S 등으로 바꿀 수 있음
FOLDER = os.environ.get("COLLECT_FOLDER", "").strip()             # 319: 결과 기록 파일 이름(logs/collect_<폴더>.json)
KEY = os.environ.get("WEATHER_KEY", "").strip()
try:
    import city as _cc
    SIDO, SIDO_CD, SGG = _cc.SIDO["full"], _cc.SIDO["hira"], _cc.SGG   # 경기도/310000/용인시, 서울특별시/110000/강남구
except (ImportError, SystemExit):
    SIDO, SIDO_CD, SGG = "경기도", "310000", CITY + "시"
GU_BY_CITY = {"용인": ["수지구", "기흥구", "처인구"], "수원": ["장안구", "권선구", "팔달구", "영통구"]}
try:   # airang-cities 저장소: 도시 설정(city.py)의 구 목록·읍면동 규칙을 그대로 쓴다 (화성·부천처럼 주소에 구가 없는 곳)
    import city as _city
    GU = [g for g in _city.GUS if g]
    _city_gu = _city.gu_of
except (ImportError, SystemExit):
    GU = GU_BY_CITY.get(CITY, [])
    _city_gu = None
SGGU_ENV = os.environ.get("HOSP_SGGU", "").strip()   # 예: "수지구=310402,기흥구=310403,처인구=310401" (자동으로 못 찾을 때만)

HIRA = "https://apis.data.go.kr/B551182/hospInfoServicev2/getHospBasisList"
ER_LIST = "https://apis.data.go.kr/B552657/ErmctInfoInqireService/getEgytListInfoInqire"
HOURS = "https://apis.data.go.kr/B552657/HsptlAsembySearchService/getHsptlMdcncListInfoInqire"
PHARM = "https://apis.data.go.kr/B552657/ErmctInsttInfoInqireService/getParmacyListInfoInqire"   # 약국 (국립중앙의료원)

# 의원 칸에서 고를 수 있는 진료과 (심평원 진료과목 코드)
DEPTS = [("11", "소아청소년과"), ("13", "이비인후과"), ("01", "내과"), ("14", "피부과"), ("12", "안과"),
         ("23", "가정의학과"), ("10", "산부인과"), ("05", "정형외과")]
# 이름으로 과를 한 번 더 확인 (코드가 틀렸을 때 잘못 붙는 것을 막음)
DEPT_HINT = {"소아청소년과": "소아", "이비인후과": "이비인후", "피부과": "피부", "안과": "안과", "산부인과": "산부인|여성", "정형외과": "정형"}
CLINIC_CL = {"31": "의원", "51": "치과의원"}
HOSP_CL = {"01": "상급종합병원", "11": "종합병원", "21": "병원", "41": "치과병원"}


def kq():
    return KEY if "%" in KEY else urllib.parse.quote(KEY, safe="")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """292(키 보호): 키를 붙인 공공데이터포털 호출은 다른 주소로 옮기라는 응답을 따라가지 않음"""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "redirect blocked", headers, fp)
_NO_REDIRECT = urllib.request.build_opener(_NoRedirect)


def _safe_err(e):
    """292(피트 지적): 오류 기록에는 오류 종류·상태 번호만 — 주소·키·응답 본문이 섞이지 않게"""
    if isinstance(e, urllib.error.HTTPError):
        return f"HTTP {e.code}"
    if isinstance(e, (_SafeErr, _Fixed, netguard.Skip)):   # 319: 미시도(고정 문구) · 292 v12(피트 v08): 이 파일이 직접 만든 안전 오류만 글을 그대로 씀('[안전]' 글자만으로 믿지 않음)
        return str(e)
    if "timed out" in str(getattr(e, "reason", e)).lower() or isinstance(e, TimeoutError):
        return f"{type(e).__name__} 연결 시간 초과(timed out)"   # 고정 문구만 — 원래 오류 글은 옮기지 않음
    return type(e).__name__


class _Fixed(RuntimeError):
    """292 v12: 고정 문구만 담는 오류(응답 본문·키를 싣지 않음)"""


class _SafeErr(RuntimeError):
    """292(피트 v07): 밖으로 올리는 오류는 종류·상태 번호만 담음. 다시 시도 판단용 표시(retry)만 함께 들고 감"""
    def __init__(self, e, retry=False):
        super().__init__("[안전] " + _safe_err(e)); self.retry = retry; self.conn = netguard.conn_error(e)


GET_TRIES = int(os.environ.get("COLLECT_TRIES", "") or 2)   # 319: 전체 시도 수(예전 3번 × 60초 → 2번 × 20초)


def get(url, params, tries=None):
    """319: 요청마다 연결 지킴이에게 먼저 묻는다(시간 예산·연속 연결 장애). 다시 시도는 연결 장애·서버 일시 오류(5xx)에만.
    끝내 안 되면 _SafeErr(종류·상태 번호만), 지킴이가 막으면 netguard.Skip('미시도')."""
    q = "ServiceKey=" + kq() + "&" + urllib.parse.urlencode(params)
    tries = tries or GET_TRIES
    last = None
    for i in range(tries):
        t = GUARD.begin()
        try:
            with _NO_REDIRECT.open(urllib.request.Request(url + "?" + q, headers={"User-Agent": "airang/1.0"}), timeout=t) as r:   # 292: 옮기기 안 따라감
                body = r.read().decode("utf-8", "replace")
            GUARD.done()
            return body
        except Exception as e:
            GUARD.done(e)
            last = e
            again = netguard.conn_error(e) or (isinstance(e, urllib.error.HTTPError) and 500 <= e.code < 600)
            if not again or i + 1 >= tries:
                break
            time.sleep(2 + i * 3)
    raise _SafeErr(last) from None   # 292(피트 v07): 예외 문구에 응답 본문·키가 실려 나가지 않게(종류·상태 번호만)


def hira(params):
    """심평원 목록을 끝까지 넘겨 가며 받는다."""
    out, page = [], 1
    while True:
        txt = get(HIRA, dict(params, pageNo=page, numOfRows=500, _type="json"))
        if txt.lstrip().startswith("<"):
            raise _Fixed("[안전] 심평원 응답이 JSON 이 아님(활용신청 확인)")   # 292: 응답 본문은 기록 안 함
        body = json.loads(txt).get("response", {}).get("body", {}) or {}
        items = (body.get("items") or {}).get("item") or []
        if isinstance(items, dict):
            items = [items]
        out += items
        total = int(body.get("totalCount") or 0)
        if page * 500 >= total or not items:
            return out
        page += 1
        time.sleep(0.4)


def xml_items(txt):
    root = ET.fromstring(txt)
    code = root.findtext(".//resultCode")
    if code not in (None, "00", "0000"):
        rc = str(code)
        raise _Fixed("[안전] 응답 코드 " + (rc if rc.isascii() and rc.isdigit() and len(rc) <= 4 else "알 수 없음"))   # 292 v12(피트 v08): 결과 문구(resultMsg)·이상한 코드는 싣지 않음
    return [{c.tag: (c.text or "").strip() for c in it} for it in root.iter("item")]


def nmc(url, params):
    out, page = [], 1
    while True:
        txt = get(url, dict(params, pageNo=page, numOfRows=500))
        if not txt.lstrip().startswith("<"):
            raise _Fixed("[안전] 국립중앙의료원 응답이 XML 이 아님")   # 292: 응답 본문은 기록 안 함
        items = xml_items(txt)
        out += items
        m = re.search(r"<totalCount>(\d+)</totalCount>", txt)
        if not items or not m or page * 500 >= int(m.group(1)):
            return out
        page += 1
        time.sleep(0.4)


def gu_of(addr):
    if _city_gu:
        g = _city_gu(addr or "")
        return "" if g == "기타" else g
    for g in GU:
        if g in (addr or ""):
            return g
    return ""


def short_addr(addr):
    a = re.sub(r"^\s*" + SIDO + r"\s*", "", addr or "")
    a = re.sub(r"^" + SGG + r"\s*", "", a)
    a = re.sub(r"\s*\(.*?\)", "", a)   # (동, 건물 이름) 은 뺀다
    return re.sub(r"\s+", " ", a).strip()[:60]


def digits(t):
    return re.sub(r"\D", "", t or "")


def sggu_codes():
    """용인 구 3개의 심평원 시군구 코드. 경기도 종합병원·병원 목록에서 찾아낸다."""
    if SGGU_ENV:
        return dict(x.split("=") for x in SGGU_ENV.split(",") if "=" in x)
    found = {}
    for cl in ("11", "21"):
        for it in hira({"sidoCd": SIDO_CD, "clCd": cl}):
            g = gu_of(it.get("addr", ""))
            if g and "용인" in it.get("addr", "") and it.get("sgguCd"):
                found.setdefault(g, str(it["sgguCd"]))
        if len(found) == len(GU):
            break
    return found


def pt(it):
    try:
        return round(float(it.get("YPos")), 5), round(float(it.get("XPos")), 5)
    except (TypeError, ValueError):
        return None, None


def row(it, kind):
    y, x = pt(it)
    addr = it.get("addr", "")
    r = {"n": it.get("yadmNm", "").strip(), "k": kind, "g": gu_of(addr), "a": short_addr(addr),
         "t": (it.get("telno") or "").strip(), "y": y, "x": x,
         "id": (it.get("ykiho") or "").strip()}   # 2026-11-05(039 피트 1차 검토 3항): 심평원 요양기호 — 같은 이름 의원이 여러 구에 있어 원문 대조에 공식 식별정보가 필요
    u = (it.get("hospUrl") or "").strip()
    if re.match(r"^https?://", u):
        r["u"] = u
    return r


DIV_CLINIC = {"의원": "의원", "치과의원": "치과의원", "보건소": "보건소", "보건지소": "보건소", "보건진료소": "보건소"}
DIV_HOSP = {"상급종합병원": "상급종합병원", "종합병원": "종합병원", "병원": "병원", "치과병원": "치과병원"}
DEPT_NAME_HINT = dict(DEPT_HINT, 내과="내과", 가정의학과="가정의학", 치과="치과")


def nmc_row(it, kind):
    try:
        y, x = round(float(it.get("wgs84Lat")), 5), round(float(it.get("wgs84Lon")), 5)
    except (TypeError, ValueError):
        y = x = None
    addr = it.get("dutyAddr", "")
    r = {"n": it.get("dutyName", "").strip(), "k": kind, "g": gu_of(addr), "a": short_addr(addr),
         "t": (it.get("dutyTel1") or "").strip(), "y": y, "x": x, "id": it.get("hpid", "")}
    h = [[it.get(f"dutyTime{i}s", ""), it.get(f"dutyTime{i}c", "")] for i in range(1, 9)]  # 월~일, 공휴일
    if any(a for a, _ in h):
        r["h"] = ["".join(p) if p[0] and p[1] else "" for p in h]
    return r


# 국립중앙의료원 진료과 코드 (QD). 2026-10-22 7개 도시 실제 데이터로 확인:
# 이름에 그 과가 들어간 의원의 85~100%가 이 코드에 들어 있었음 (도시마다 자동 판정이 흔들려서 고정)
NMC_DEPT = {"내과": "D001", "소아청소년과": "D002", "피부과": "D005", "정형외과": "D008", "산부인과": "D011",
            "안과": "D012", "이비인후과": "D013", "가정의학과": "D022"}


def nmc_depts(items_by_id):
    """진료과마다 그 코드로 불러서 붙인다. 이름과 많이 어긋나면 기록에 '확인 필요'를 남긴다."""
    for dept, code in NMC_DEPT.items():
        try:
            ids = {it.get("hpid") for it in nmc(HOURS, {"Q0": SIDO, "Q1": SGG, "QD": code})} & set(items_by_id)
        except Exception as e:
            print(f"  진료과 {dept}({code}) 실패:", _safe_err(e))
            continue
        named = {i for i, r in items_by_id.items() if re.search(DEPT_NAME_HINT[dept], r["n"])}
        cover = len(ids & named) / len(named) if named else 1
        print(f"  진료과 {dept} {code}: {len(ids)}곳 (이름에 과가 있는 {len(named)}곳 중 {cover:.0%} 포함){'  ← 확인 필요' if named and cover < 0.6 else ''}")
        for i in ids:
            if dept not in items_by_id[i]["d"]:
                items_by_id[i]["d"].append(dept)
        time.sleep(0.3)


def main():
    global GUARD
    GUARD = netguard.Guard(budget_s=420, req_timeout=20, streak=3, clock=GUARD.clock)   # 319: 실행마다 새 지킴이(시간 예산·연속 장애 수를 0부터)
    if not KEY:
        raise SystemExit("WEATHER_KEY 없음")
    today = datetime.now(KST)
    result = {"city": CITY, "updated": today.strftime("%Y-%m-%d %H:%M"), "depts": [d for _, d in DEPTS] + ["치과"],
              "src": {"nmc": False, "er": False, "pharm": False}, "clinics": [], "hospitals": [], "er": [], "pharm": []}

    # 1) 국립중앙의료원 병·의원 찾기 — 종류·주소·전화·위치·진료시간·응급실 운영 여부
    nmc_all = []
    try:
        nmc_all = nmc(HOURS, {"Q0": SIDO, "Q1": SGG})
        print(f"  병·의원 {len(nmc_all)}곳 받음. 종류:", dict(Counter(it.get("dutyDivNam", "") for it in nmc_all).most_common(15)))
        if nmc_all:
            print("  칸:", sorted(nmc_all[0].keys()))
        clinics, hosps = {}, {}
        for it in nmc_all:
            div = (it.get("dutyDivNam") or "").strip()
            if div in DIV_CLINIC:
                r = nmc_row(it, DIV_CLINIC[div])
                r["d"] = ["치과"] if "치과" in div else []
                clinics[r["id"]] = r
            elif div in DIV_HOSP:
                hosps[nmc_row(it, DIV_HOSP[div])["id"]] = nmc_row(it, DIV_HOSP[div])
        nmc_depts(clinics)
        # P0-4(2026-11-03): 이름에 든 진료과(8개 밖의 정신건강의학과·성형외과 등 전부)를 대표 과목 p 로, 나머지는 '신고 과목'
        import importlib.util, os as _os
        _spec = importlib.util.spec_from_file_location("fix_depts", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "tools", "fix_depts.py"))
        _fd = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_fd)
        for c in clinics.values():
            _fd.fix(c)
        for h in hosps.values():
            _fd.fix(h)
        order = {"상급종합병원": 0, "종합병원": 1, "병원": 2, "치과병원": 3}
        result["clinics"] = sorted(clinics.values(), key=lambda r: (r["g"], r["n"]))
        result["hospitals"] = sorted(hosps.values(), key=lambda r: (order.get(r["k"], 9), r["g"], r["n"]))
        result["src"]["nmc"] = bool(clinics or hosps)
        print(f"  의원 {len(clinics)}곳, 병원 {len(hosps)}곳")
    except Exception as e:
        print("  병·의원 찾기 실패:", _safe_err(e))

    # 2) 응급실 — 응급의료기관 서비스(응급실 전화 포함)가 되면 그것, 아니면 병·의원 목록의 '응급실 운영' 표시
    rank = {"권역응급의료센터": 0, "지역응급의료센터": 1, "지역응급의료기관": 2}
    try:
        for it in nmc(ER_LIST, {"Q0": SIDO, "Q1": SGG}):
            r = nmc_row(it, it.get("dutyEmclsName", "") or "응급실")
            r["t"] = it.get("dutyTel3") or r["t"]
            r.pop("h", None)
            result["er"].append(r)
        result["src"]["er"] = "er"
    except Exception as e:
        print("  응급의료기관 서비스 실패 → 병·의원 목록에서 응급실 운영 기관을 씀:", _safe_err(e))
        for it in nmc_all:
            if str(it.get("dutyEryn", "")).strip() == "1":
                r = nmc_row(it, (it.get("dutyEmclsName") or "").strip() or "응급실 운영")
                r["t"] = (it.get("dutyTel3") or "").strip() or r["t"]   # 응급실 직통
                r.pop("h", None)
                result["er"].append(r)
        result["src"]["er"] = "list" if result["er"] else False
    result["er"].sort(key=lambda r: (rank.get(r["k"], 3), r["n"]))
    print(f"  응급실 {len(result['er'])}곳")

    # 3) 약국 — 가짜 번호(031-000-0000 등)는 빼고, 같은 이름·주소는 하나로. 실패하면 지난번 약국 목록을 그대로 둔다
    try:
        seen = {}
        for it in nmc(PHARM, {"Q0": SIDO, "Q1": SGG}):
            r = nmc_row(it, "약국")
            if not r["n"]:
                continue
            if re.search(r"-0{3,4}-0{4}$|^0{2,3}-|^\D*$", r["t"] or "x"):
                r["t"] = ""
            k = (re.sub(r"\s", "", r["n"]), re.sub(r"\s", "", r["a"]))
            if k in seen:
                if not seen[k]["t"] and r["t"]:
                    seen[k]["t"] = r["t"]
                continue
            seen[k] = r
        result["pharm"] = sorted(seen.values(), key=lambda r: (r["g"], r["n"]))
        result["src"]["pharm"] = bool(result["pharm"])
        print(f"  약국 {len(result['pharm'])}곳 (전화 있는 곳 {sum(1 for r in result['pharm'] if r['t'])})")
    except Exception as e:
        print("  약국 실패:", _safe_err(e))
        try:
            result["pharm"] = json.load(open("output/hospitals.json", encoding="utf-8")).get("pharm", [])
            result["src"]["pharm"] = "prev" if result["pharm"] else False
        except (OSError, ValueError):
            pass

    # 2026-11-09 피트 038 검수: 재검수 표에 원자료 기관 ID(국립중앙의료원 hpid / 심평원 ykiho)가 필요 → 지우지 않고 남김(공개 기관 코드, 개인정보 아님)
    result["fetched_at"] = datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    if not result["src"]["nmc"] and not result["src"]["er"]:
        res, why, code = GUARD.verdict(False)
        netguard.record("hospitals", FOLDER, CITY, res, why, GUARD.stats())
        print(f"  결과: {res}({why}) — 호출 {GUARD.calls}번 · 연결 장애 {GUARD.conn_fail} · 미시도 {GUARD.skipped} · {GUARD.budget - GUARD.left():.0f}초")
        print("병원 정보를 못 받음 — 저장하지 않음 (직전 공개본 유지)")
        raise SystemExit(code)   # 319: 종료 코드 3 = 서버 연결 장애, 4 = 시간 예산, 2 = 자료 부족 — 워크플로가 연결 장애면 한 번 더 해 봄
    os.makedirs("output", exist_ok=True)
    with open("output/hospitals.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, separators=(",", ":"))
    print("  저장:", os.path.getsize("output/hospitals.json") // 1024, "KB")
    part = ", ".join(k for k, v in result["src"].items() if not v or v == "prev")   # er 은 "er"·"list" 모두 이번에 받은 것
    res, why, code = GUARD.verdict(True, f"일부 지난번 것 유지: {part}" if part else "")
    netguard.record("hospitals", FOLDER, CITY, res, why, GUARD.stats())
    print(f"  결과: {res}{'(' + why + ')' if why else ''} — 호출 {GUARD.calls}번 · 연결 장애 {GUARD.conn_fail} · 미시도 {GUARD.skipped}")


if __name__ == "__main__":
    main()

"""도시 공공도서관 목록 수집기 (도서관 정보나루 정보공개 도서관 조회 API)

시 도서관 열람실 실시간 좌석을 공개 API로 내놓지 않아서, 대신
도서관별 주소·전화·운영시간·휴관일·장서 수를 output/libs.json 으로 저장한다. (LIB_KEY 필요)
앱의 '도서관' 탭이 이 파일을 읽는다.
"""

import json
import urllib.parse
import urllib.request
import urllib.error
import os
import re
from datetime import datetime, timedelta, timezone

import lib4
import city as _city
from city import C, AREA, gu_of, in_area, SIDO

KST = timezone(timedelta(hours=9))
SKIP = re.compile(r"작은도서관|교도소|대학|병원|사단|부대|법원|교회|성당")  # 일반 가족이 이용하기 어려운 곳


# 276: 12-23 수집에서 중구 목록에 유성구 '전민도서관'·대덕구 '석봉도서관'이 섞임.
# 정보나루 세부지역(dtl_region) 결과를 주소 검사 없이 그대로 담은 것이 원인 → 모든 경로(정보나루·주소로 더 찾기·표준데이터)에 주소 검사를 건다.
SIBLINGS = sorted({v["area"] for v in _city.CITIES.values() if v.get("sido") == _city.SIDO_NAME and v.get("area")}, key=len, reverse=True)
OTHER_SIDO = re.compile(r"서울특별시|부산광역시|대구광역시|인천광역시|광주광역시|울산광역시|세종특별자치시|경기도|강원|충청북도|충청남도|전라|전북|경상|제주"
                        .replace(re.escape(SIDO["full"]), "(?!)"))


def addr_judge(addr, area=None):
    """도서관 주소 판정: ok(우리 구) / other(같은 시·도 다른 구 또는 다른 시·도) / unknown(구 이름 없음·주소 없음).
    주소에서 가장 먼저 나오는 '시·도 안 구 이름'(앞뒤가 한글이 아닌 낱말)을 그 도서관의 구로 본다 — '동구청로' 같은 길 이름은 낱말이 아니라 안 셈."""
    area = area or AREA
    a = " ".join(str(addr or "").split())
    if not a:
        return "unknown"
    if OTHER_SIDO.search(a):
        return "other"
    first = None
    for g in SIBLINGS:
        m = re.search(r"(?<![가-힣])" + re.escape(g) + r"(?![가-힣])", a)
        if m and (first is None or m.start() < first[0]):
            first = (m.start(), g)
    if first is None:
        return "unknown"
    return "ok" if first[1] == area else "other"


DROPPED = []   # 빠진 도서관 기록(로그용) — (경로, 이름, 주소, 까닭)


def keep_addr(name, addr, via):
    """276 v2(피트 보완): 다른 구 주소뿐 아니라 주소를 확인할 수 없는 곳(빈 주소·구 이름 없음)도 공개 목록에서 뺀다.
    엉뚱한 구 목록에 끼는 것보다 빠지는 편이 안전하다 — 빠진 곳은 로그에 이름·주소를 남겨 사람이 확인한다."""
    j = addr_judge(addr)
    if j == "other":
        DROPPED.append((via, name, addr, "다른 구"))
        print(f"  ✂ 다른 구 주소라 뺌 [{via}] {name} · {addr}")
        return False
    if j == "unknown":
        DROPPED.append((via, name, addr, "주소 확인 불가"))
        print(f"  ✂ 주소로 구를 확인할 수 없어 뺌 [{via}] {name} · {addr or '주소 없음'}")
        return False
    return True


# 276 v4(피트 12-24): 원천 자료(정보나루·표준데이터)의 주소가 공식 안내와 다른 곳만 바로잡는다 — 이름·구가 정확히 같을 때만.
# 근거와 확인일을 함께 적고, 고친 사실은 로그에 남긴다. 새로 추가하려면 공식 누리집 '찾아오시는 길'로 확인한 뒤에만.
ADDR_FIX = {
    ("유성구", "용산도서관"): ("대전광역시 유성구 배울1로 118", "용산도서관 공식 '찾아오시는 길'(피트 확인 12-24) — 원천 자료는 아가랑도서관 주소(반석로 78)로 잘못 들어옴"),
}


def fix_addr(libs):
    for l in libs:
        k = (l.get("gu") or "", re.sub(r"\s+", "", l.get("name") or ""))
        if k in ADDR_FIX and l.get("addr") != ADDR_FIX[k][0]:
            print(f"  ✎ 주소 바로잡음 {l.get('name')} · {l.get('addr')} → {ADDR_FIX[k][0]} ({ADDR_FIX[k][1]})")
            l["addr"] = ADDR_FIX[k][0]
    return libs


CARRY_DAYS = 14   # 276 v5(피트 12-24): 이번 수집에서 원천 자료 일부가 안 와 빠진 도서관은 직전 공개본 것을 최대 14일 유지


def carry_over(libs, path="output/libs.json", now=None):
    """276 v5: 직전 공개본(output/libs.json — 워크플로가 data/<구>/ 에서 복사)에 있었는데 이번에 안 들어온 도서관은
    마지막으로 확인된 날(seen_at)부터 CARRY_DAYS 안이면 그대로 둔다(같은 구·주소 검사 통과한 것만). 넘으면 뺀다."""
    now = now or datetime.now(KST)
    today = now.strftime("%Y-%m-%d")
    for l in libs:
        l["seen_at"] = today
        l.pop("carried", None)
    try:
        old = json.load(open(path, encoding="utf-8")).get("libraries") or []
    except Exception:
        return libs
    have = {re.sub(r"\s+", "", l.get("name") or "") for l in libs}
    for o in old:
        nm = re.sub(r"\s+", "", o.get("name") or "")
        if not nm or nm in have:
            continue
        seen = o.get("seen_at") or ""
        if not seen or (now - datetime.strptime(seen, "%Y-%m-%d").replace(tzinfo=KST)).days > CARRY_DAYS:
            print(f"  ✂ {CARRY_DAYS}일 넘게 원천 자료에 없어 뺌 {o.get('name')} (마지막 확인 {seen or '기록 없음'})")
            continue
        if addr_judge(o.get("addr")) != "ok":
            continue
        print(f"  ↺ 이번 수집에 안 들어와 직전 자료 유지 {o.get('name')} (마지막 확인 {seen})")
        libs.append(dict(o, carried=True))
        have.add(nm)
    return fix_addr(libs)


def dedupe(libs):
    """276 v2: 이름+주소가 같은 도서관은 한 번만(띄어쓰기·괄호 차이는 같은 것으로 봄). 먼저 들어온 것(정보나루)을 남긴다.
    276 v3: 같은 주소의 'OO평생학습도서관' + 'OO도서관' 짝은 'OO도서관'만 남긴다(아래)."""
    out, seen = [], set()
    for l in libs:
        k = (re.sub(r"\s+", "", l.get("name") or ""), re.sub(r"[\s()]+", "", l.get("addr") or ""))
        if k in seen:
            print(f"  ✂ 같은 이름·주소 중복이라 뺌 {l.get('name')} · {l.get('addr')}")
            continue
        seen.add(k)
        out.append(l)
    # 276 v3: 같은 주소에 'OO평생학습도서관'과 'OO도서관'이 함께 있으면 같은 곳의 두 이름으로 보고 'OO도서관'만 남긴다.
    # 근거: 대덕구 도서관 관리 운영 조례 개정안 별표 1(대덕구 공보) — "안산도서관 대전광역시 대덕구 계족로663번길 25 (법동)",
    # 대덕구 도서관은 신탄진·안산·송촌·석봉 4곳뿐이고 '안산평생학습도서관'이라는 곳은 없다. 이름 모양이 정확히 이 짝일 때만 뺀다(산성·산성어린이처럼 이름이 다른 곳은 그대로).
    addr_names = {(re.sub(r"[\s()]+", "", l.get("addr") or ""), re.sub(r"\s+", "", l.get("name") or "")) for l in out}
    keep = []
    for l in out:
        nm = re.sub(r"\s+", "", l.get("name") or "")
        a = re.sub(r"[\s()]+", "", l.get("addr") or "")
        if nm.endswith("평생학습도서관") and (a, nm.replace("평생학습도서관", "도서관")) in addr_names:
            print(f"  ✂ 같은 주소·같은 곳의 다른 이름이라 뺌 {l.get('name')} · {l.get('addr')} (→ {nm.replace('평생학습도서관', '도서관')})")
            continue
        keep.append(l)
    return keep


def norm_lib(n):
    return re.sub(r"\W|구립|시립|군립|도립|인천광역시|서울특별시|경기도|교육청|" + re.escape(AREA[:-1]), "", n or "")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """292(피트 보안 지적, 키 보호): 다른 주소로 옮기라는 응답을 따라가지 않음 — https 에서 http·다른 서버로 키가 넘어가는 일 차단"""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "redirect blocked", headers, fp)
_NO_REDIRECT = urllib.request.build_opener(_NoRedirect)


def _safe_err(e):
    """292: 기록에는 오류 종류·상태 번호만(주소·키 출력 안 함)"""
    if isinstance(e, urllib.error.HTTPError):
        return f"HTTP {e.code}"
    return type(e).__name__


def std_libs(known):
    key = urllib.parse.unquote(os.environ.get("WEATHER_KEY", "").strip())
    if not key:
        return []
    rows = []
    for page in range(1, 6):
        q = urllib.parse.urlencode({"serviceKey": key, "type": "json", "pageNo": page, "numOfRows": 1000, "ctprvnNm": SIDO["full"]})
        with _NO_REDIRECT.open(urllib.request.Request("https://api.data.go.kr/openapi/tn_pubr_public_lbrry_api?" + q, headers={"User-Agent": "airang"}), timeout=90) as r:   # 292(키 보호): https 만, 다른 주소로 옮기기 안 따라감
            d = json.loads(r.read().decode("utf-8", "replace"))
        it = d["body"]["items"]
        it = it.get("item", []) if isinstance(it, dict) else it
        rows += it
        if len(it) < 1000:
            break
    hm = lambda a, b: f"{a}~{b}" if a and b and a != "00:00" else ""
    out = []
    for r in rows:
        if r.get("lbrrySe") not in ("공공도서관", "어린이도서관"):
            continue
        addr = r.get("rdnmadr") or r.get("lnmadr") or ""
        if not in_area(addr):
            continue
        name = " ".join((r.get("lbrryNm") or "").split())
        if not keep_addr(name, addr, "표준데이터"):
            continue
        k = norm_lib(name)
        if not name or SKIP.search(name) or any(k == x or (min(len(k), len(x)) >= 4 and (k in x or x in k)) for x in known):   # '갈산도서관' = '부평구립갈산도서관'
            continue
        known.add(k)
        wk, sat = hm(r.get("weekdayOperOpenHhmm"), r.get("weekdayOperColseHhmm")), hm(r.get("satOperOperOpenHhmm"), r.get("satOperCloseHhmm"))
        home = (r.get("homepageUrl") or "").strip()
        out.append({"name": name, "gu": (lambda g: "" if g == "기타" else g)(gu_of(addr)), "status": "none", "message": "", "rooms": [], "link": "",
                    "home": home if home.startswith("http") else ("https://" + home if home else ""), "code": "",
                    "addr": addr, "tel": (r.get("phoneNumber") or "").strip(),
                    "hours": ", ".join(x for x in (f"평일 {wk}" if wk else "", f"토요일 {sat}" if sat else "") if x),
                    "closed": (r.get("closeDay") or "").replace("+", ", "), "books": int(re.sub(r"\D", "", str(r.get("bookCo") or "")) or 0),
                    "lat": r.get("latitude") or "", "lng": r.get("longitude") or ""})
    return out


def main():
    if not lib4.KEY:
        raise SystemExit("LIB_KEY가 없습니다. data4library.kr 에서 인증키를 받아 저장소 Secrets에 LIB_KEY로 넣어 주세요.")
    libs, seen = [], set()
    for gu, code in lib4.GU.items():
        resp = lib4.call("libSrch", region=lib4.REGION, dtl_region=code, pageNo=1, pageSize=200)
        rows = lib4.items(resp, "libs", "lib")
        print(f"{gu}: 도서관 {len(rows)}곳")
        for r in rows:
            name = " ".join(str(r.get("libName") or "").split())
            if not name or name in seen or SKIP.search(name):
                continue
            if not keep_addr(name, r.get("address") or "", f"정보나루 {code}"):
                continue
            seen.add(name)
            home = (r.get("homepage") or "").strip()
            if home and not home.startswith("http"):
                home = "https://" + home.lstrip("/")
            libs.append({
                "name": name, "gu": (gu if gu in C["gus"] else (lambda g: "" if g == "기타" else g)(gu_of(r.get("address") or ""))), "status": "none", "message": "", "rooms": [], "link": "",
                "home": home, "code": str(r.get("libCode") or ""),
                "addr": " ".join(str(r.get("address") or "").split()), "tel": (r.get("tel") or "").strip(),
                "hours": " ".join(str(r.get("operatingTime") or "").split()),
                "closed": " ".join(str(r.get("closed") or "").split()),
                "books": int(re.sub(r"\D", "", str(r.get("BookCount") or "")) or 0),  # "-" 같은 값은 0
                "lat": r.get("latitude") or "", "lng": r.get("longitude") or "",
            })
    # 세부지역 코드로 안 잡히는 도서관 (예: 인천 미추홀구 — 정보나루에 세부지역 코드 없음) → 시도 전체에서 주소로 찾기
    resp = lib4.call("libSrch", region=lib4.REGION, pageNo=1, pageSize=500)
    extra = 0
    for r in lib4.items(resp, "libs", "lib"):
        name = " ".join(str(r.get("libName") or "").split())
        if not name or name in seen or SKIP.search(name) or not in_area(r.get("address") or ""):
            continue
        if not keep_addr(name, r.get("address") or "", "주소로 더 찾기"):
            continue
        seen.add(name); extra += 1
        home = (r.get("homepage") or "").strip()
        if home and not home.startswith("http"):
            home = "https://" + home.lstrip("/")
        libs.append({"name": name, "gu": (lambda g: "" if g == "기타" else g)(gu_of(r.get("address") or "")), "status": "none", "message": "", "rooms": [], "link": "",
                     "home": home, "code": str(r.get("libCode") or ""), "addr": " ".join(str(r.get("address") or "").split()), "tel": (r.get("tel") or "").strip(),
                     "hours": " ".join(str(r.get("operatingTime") or "").split()), "closed": " ".join(str(r.get("closed") or "").split()),
                     "books": int(re.sub(r"\D", "", str(r.get("BookCount") or "")) or 0), "lat": r.get("latitude") or "", "lng": r.get("longitude") or ""})
    if extra:
        print(f"  주소로 더 찾은 도서관 {extra}곳")
    # 공공데이터포털 전국도서관표준데이터: 정보나루에 없는 구립·시립 공공·어린이도서관 채우기 (WEATHER_KEY = 공공데이터포털 키)
    try:
        extra = std_libs({norm_lib(n) for n in seen})
        libs += extra
        print(f"  표준데이터로 더한 도서관 {len(extra)}곳")
    except Exception as e:
        print("  표준데이터 건너뜀:", _safe_err(e))   # 292: 오류 문구에 키·주소가 섞이지 않게
    if DROPPED:
        print(f"  주소 검사로 뺀 도서관 {len(DROPPED)}곳: " + ", ".join(f"{n}({why})" for _, n, _, why in DROPPED))
    libs = dedupe(carry_over(fix_addr(libs)))   # 276 v6(피트): 직전 자료를 합친 뒤 중복 제거를 다시
    if not libs:
        raise SystemExit("도서관 목록을 하나도 가져오지 못했습니다")
    order = list(C["gus"]) + [""]
    libs.sort(key=lambda l: (order.index(l["gu"]) if l["gu"] in order else 9, l["name"]))
    os.makedirs("output", exist_ok=True)
    result = {"updated_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"),
              "source": "도서관 정보나루 (국립중앙도서관)", "source_url": C.get("lib_home", ""), "libraries": libs}
    with open("output/libs.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"{AREA} 도서관 {len(libs)}곳 저장")
    for l in libs:   # 276 v2: 전체 목록을 이름·주소로 남긴다(libs.json 은 아직 공개 제외라 저장소에 사본이 없음 → 로그로 원문 대조)
        print(f"  · {l['name']} · {l['addr']} · {l['hours'][:30]} · 휴관 {l['closed'][:30]}")


if __name__ == "__main__":
    main()
